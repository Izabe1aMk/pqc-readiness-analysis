"""Training-CV permutation importance on raw columns; never uses holdout labels."""
from common import *
from importlib import import_module
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

make_model = import_module('09_train_models').make_model
REPEATS = 10

def main():
    a = arguments(__doc__)
    train, _ = load_splits(a)
    winners = selected_models(a)
    out = a.out / 'advanced_analysis'
    out.mkdir(exist_ok=True)
    rows = []
    # Same folds and selected hyperparameters as stage 09; exploratory, not nested CV.
    for track, info in winners.items():
        features = list(info['features'])
        blocks = {f: [f] for f in features}
        # Country and region are correlated; joint permutation retains their relationship.
        if {'country', 'region'}.issubset(features):
            blocks['country_and_region_joint'] = ['country', 'region']
        if set(INFRA).issubset(features):
            blocks['infrastructure_joint'] = list(INFRA)
        for fold, (tr, va) in enumerate(cv_splits(train), 1):
            fit, val = train.iloc[tr], train.iloc[va]
            model = make_model(info['model'], features)
            model.fit(fit[features], fit[TARGET])
            x, y = val[features].copy(), val[TARGET]
            baseline = roc_auc_score(y, model.predict_proba(x)[:, 1])
            rng = np.random.default_rng(SEED + fold)
            for repeat in range(1, REPEATS + 1):
                order = rng.permutation(len(x))
                for name, cols in blocks.items():
                    shuffled = x.copy()
                    for col in cols:
                        # Assign positionally, not by the original pandas index.
                        shuffled[col] = x[col].iloc[order].to_numpy()
                    auc = roc_auc_score(y, model.predict_proba(shuffled)[:, 1])
                    rows.append(dict(track=track, model=info['model'], fold=fold,
                                     repeat=repeat, feature=name, kind='single' if len(cols)==1 else 'joint',
                                     n_validation=len(x), baseline_auc=baseline,
                                     permuted_auc=auc, auc_drop=baseline-auc))
        print('Permutation importance:', track, flush=True)
    detail = pd.DataFrame(rows)
    detail.to_csv(out/'permutation_importance_repeats.csv', index=False)
    folds = detail.groupby(['track','feature','kind','fold'], as_index=False).auc_drop.mean()
    folds.to_csv(out/'permutation_importance_folds.csv', index=False)
    summary = folds.groupby(['track','feature','kind']).auc_drop.agg(mean_auc_drop='mean', fold_sd='std', folds='count').reset_index()
    summary = summary.sort_values(['track','mean_auc_drop'], ascending=[True,False])
    summary.to_csv(out/'permutation_importance_summary.csv', index=False)
    for track, d in summary[summary.kind.eq('single')].groupby('track'):
        d = d.sort_values('mean_auc_drop')
        fig, ax = plt.subplots(figsize=(9, max(3, .45*len(d)+1.5)))
        ax.barh(d.feature.str.replace('measurement_', '', regex=False), d.mean_auc_drop, xerr=d.fold_sd.fillna(0))
        ax.axvline(0, color='black', linewidth=.8)
        ax.set(xlabel='Mean validation ROC-AUC decrease (±1 fold SD)', title=track.replace('_',' '))
        fig.tight_layout(); fig.savefig(out/f'importance_{track}.png', dpi=150); plt.close(fig)
    write_json(out/'importance_notes.json', {'repeats_per_fold':REPEATS, 'split_sha256':digest(a.out/'split_assignments.csv'), 'limitations': ['Uses selected models and the same training CV folds; exploratory.', 'Marginal permutations can create unrealistic combinations and correlated features can mask each other.', 'Joint blocks are not additive with individual effects.', 'Fold SD is descriptive, not a confidence interval.', 'Same-snapshot infrastructure is associational, not causal or prospective.']})
    print(summary[summary.track.eq('combined_association')].to_string(index=False))
    print('Saved feature importance in', out)

if __name__ == '__main__':
    main()
