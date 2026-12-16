"""Training-only robustness checks: metadata, sample size, feature ablation and endpoint selection."""
from common import *
from importlib import import_module
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

make_model = import_module('09_train_models').make_model
CONTROL_REPEATS = 3

def no_fallback(df):
    return df['measurement_www_fallback_used'].astype('string').str.lower().isin(['false','0','0.0'])

def size_control(pool, reference, rng):
    # Sample whole groups from the full pool to approximately match the stronger-evidence training row count.
    ids = np.array(pool.group_id.unique(), dtype=object, copy=True)
    rng.shuffle(ids)
    counts = pool.groupby('group_id').size().reindex(ids).to_numpy()
    k = int(np.argmin(np.abs(np.cumsum(counts)-len(reference))))+1
    return pool[pool.group_id.isin(ids[:k])]

def evaluate(rows, experiment, name, fold, repeat, fit, val, feats, subset, model):
    base = dict(experiment=experiment, model=name, fold=fold, repeat=repeat, validation_subset=subset,
                n_train=len(fit), n_validation=len(val), train_positive=int(fit[TARGET].sum()),
                validation_positive=int(val[TARGET].sum()), n_features=len(feats), features='|'.join(feats))
    assert not set(fit.group_id)&set(val.group_id)
    if model is None or val[TARGET].nunique()!=2:
        rows.append(dict(**base, status='SKIPPED_ONE_CLASS_OR_EMPTY')); return
    x, y = val[feats], val[TARGET]
    rows.append(dict(**base, status='OK', **scores(y, model.predict(x), model.predict_proba(x)[:,1])))

def main():
    a = arguments(__doc__); train, _ = load_splits(a); winners = selected_models(a)
    out = a.out/'advanced_analysis'; out.mkdir(exist_ok=True)
    name = winners['combined_association']['model']; feats = list(winners['combined_association']['features'])
    if 'measurement_www_fallback_used' not in train:
        raise ValueError('Missing fallback provenance; cannot perform endpoint sensitivity test.')
    rows=[]
    for fold, (tr, va) in enumerate(cv_splits(train),1):
        pool, val = train.iloc[tr], train.iloc[va]
        stronger = pool[pool.metadata_status.isin(GOOD_METADATA)]
        masks = {'all':val, 'stronger_metadata':val[val.metadata_status.isin(GOOD_METADATA)], 'no_www_fallback':val[no_fallback(val)]}
        # Keep the same estimator and CV folds, changing only training eligibility or input columns.
        configs = [('all_combined',pool,feats,1), ('stronger_metadata_train',stronger,feats,1),
                   ('exclude_conflict_train',pool[~pool.metadata_status.eq('CONFLICT_REVIEW')],feats,1),
                   ('no_www_fallback_train',pool[no_fallback(pool)],feats,1),
                   ('without_provider',pool,[f for f in feats if f!='measurement_edge_provider'],1),
                   ('organization_only_same_model',pool,RANK+ORG,1),
                   ('infrastructure_only_same_model',pool,RANK+INFRA,1),
                   ('rank_only_same_model',pool,RANK,1)]
        if len(stronger):
            for r in range(1, CONTROL_REPEATS+1):
                configs.append(('size_matched_all_metadata',size_control(pool,stronger,np.random.default_rng(SEED+100*fold+r)),feats,r))
        for experiment, fit, columns, repeat in configs:
            model=None
            if fit[TARGET].nunique()==2:
                model=make_model(name,columns); model.fit(fit[columns],fit[TARGET])
            for subset, validation in masks.items():
                evaluate(rows,experiment,name,fold,repeat,fit,validation,columns,subset,model)
        print('Sensitivity fold',fold,'complete',flush=True)
    detail=pd.DataFrame(rows); detail.to_csv(out/'sensitivity_fold_scores.csv',index=False)
    metrics=['accuracy','balanced_accuracy','precision','recall','f1','roc_auc','average_precision']
    ok=detail[detail.status.eq('OK')].copy()
    keys=['experiment','validation_subset','fold']
    # Average repeated controls within each fold before calculating between-fold SD.
    foldmeans=ok.groupby(keys,as_index=False)[['n_train','n_validation',*metrics]].mean()
    ref=foldmeans[foldmeans.experiment.eq('all_combined')][['validation_subset','fold','roc_auc']].rename(columns={'roc_auc':'baseline_auc'})
    foldmeans=foldmeans.merge(ref,on=['validation_subset','fold'],validate='many_to_one')
    foldmeans['auc_delta_vs_all_combined']=foldmeans.roc_auc-foldmeans.baseline_auc
    foldmeans.to_csv(out/'sensitivity_paired_folds.csv',index=False)
    summary=foldmeans.groupby(['experiment','validation_subset'])[['n_train','n_validation',*metrics,'auc_delta_vs_all_combined']].agg(['mean','std'])
    summary.columns=['_'.join(c) for c in summary.columns]; summary=summary.reset_index()
    summary=summary.merge(foldmeans.groupby(['experiment','validation_subset']).fold.nunique().rename('folds').reset_index())
    summary.to_csv(out/'sensitivity_summary.csv',index=False)
    for subset,d in summary.groupby('validation_subset'):
        d=d.sort_values('roc_auc_mean'); fig,ax=plt.subplots(figsize=(9,5.5))
        ax.barh(d.experiment,d.roc_auc_mean,xerr=d.roc_auc_std.fillna(0)); ax.set(xlim=(0,1.05),xlabel='Mean CV ROC-AUC (±1 fold SD)',title='Validation: '+subset.replace('_',' ')); ax.axvline(.5,color='black',linestyle='--',linewidth=.8)
        fig.tight_layout(); fig.savefig(out/f'sensitivity_{subset}.png',dpi=150); plt.close(fig)
    write_json(out/'sensitivity_notes.json', {'split_sha256':digest(a.out/'split_assignments.csv'),'control_repeats':CONTROL_REPEATS,'estimator':name,'limitations':['No held-out data used for fitting or scoring here.', 'Stronger metadata is not fully verified; this restriction changes population composition.', 'Size controls match row counts approximately using whole groups, not class or sector composition.', 'Compare experiments within the same validation subset and fold; compare paired AUC deltas.', 'No-www-fallback restriction is outcome-dependent selection; it is not an independent apex-only analysis.', 'Apex-specific infrastructure measurements are absent from the integrated CSV. No causal or prospective leakage claim can be established.', 'All models are exploratory because original model selection reused these folds.']})
    print(summary[summary.validation_subset.eq('all')][['experiment','n_train_mean','roc_auc_mean','auc_delta_vs_all_combined_mean','folds']].to_string(index=False))
    print('Saved sensitivity analysis in',out)

if __name__=='__main__':
    main()
