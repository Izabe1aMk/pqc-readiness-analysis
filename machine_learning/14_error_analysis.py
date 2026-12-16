"""Describe frozen held-out prediction errors by subgroup; no fitting or threshold tuning."""
from common import *
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

MIN_N=20
MIN_CLASS=5

def summarize(d):
    y=d[TARGET].to_numpy(); p=d.prediction.to_numpy()
    tn=int(((y==0)&(p==0)).sum()); fp=int(((y==0)&(p==1)).sum())
    fn=int(((y==1)&(p==0)).sum()); tp=int(((y==1)&(p==1)).sum())
    n=len(d); both=(tp+fn>0 and tn+fp>0)
    ratio=lambda a,b: a/b if b else np.nan
    return dict(n=n,positive=tp+fn,classical=tn+fp,tn=tn,fp=fp,fn=fn,tp=tp,
                accuracy=ratio(tp+tn,n),error_rate=ratio(fp+fn,n),precision=ratio(tp,tp+fp),
                recall=ratio(tp,tp+fn),specificity=ratio(tn,tn+fp),false_positive_rate=ratio(fp,tn+fp),
                false_negative_rate=ratio(fn,tp+fn),f1=ratio(2*tp,2*tp+fp+fn),
                balanced_accuracy=(ratio(tp,tp+fn)+ratio(tn,tn+fp))/2 if both else np.nan,
                roc_auc=roc_auc_score(y,d.probability) if both else np.nan,
                mean_probability=d.probability.mean(), small_group=(n<MIN_N or min(tp+fn,tn+fp)<MIN_CLASS))

def main():
    a=arguments(__doc__); _,test=load_splits(a); winners=selected_models(a)
    out=a.out/'advanced_analysis'; out.mkdir(exist_ok=True)
    path=a.out/'holdout_predictions.csv'; pred=pd.read_csv(path)
    required={DOMAIN,'track','group_id',TARGET,'prediction','probability','metadata_status'}
    if missing:=required-set(pred): raise ValueError(f'Missing prediction fields: {missing}')
    if pred.duplicated(['track',DOMAIN]).any(): raise ValueError('Duplicate prediction rows')
    if set(pred.track)!=set(winners): raise ValueError('Prediction tracks differ from stage 09')
    if not pred.prediction.isin([0,1]).all() or not pred.probability.between(0,1).all(): raise ValueError('Invalid predictions')
    dimensions=['sector','region','country','measurement_edge_provider','measurement_www_fallback_used','metadata_status']
    expected=test[[DOMAIN,TARGET,'group_id','metadata_status']].rename(columns={TARGET:'expected_y','group_id':'expected_group','metadata_status':'expected_metadata'})
    joined=pred.merge(expected,on=DOMAIN,how='left',validate='many_to_one')
    if not (joined[TARGET].eq(joined.expected_y)&joined.group_id.eq(joined.expected_group)&joined.metadata_status.eq(joined.expected_metadata)).all(): raise ValueError('Predictions do not match current split labels/groups/metadata')
    for track,d in joined.groupby('track'):
        if set(d[DOMAIN])!=set(test[DOMAIN]): raise ValueError(f'Holdout domain mismatch: {track}')
    # Confirm frozen metrics match the saved stage-11 results, if available.
    reported=pd.read_csv(a.out/'holdout_metrics.csv'); reported=reported[reported.subset.eq('all')].set_index('track')
    for track,d in joined.groupby('track'):
        check=summarize(d)
        for key in ['accuracy','balanced_accuracy','roc_auc','f1']:
            if not np.isclose(check[key],reported.loc[track,key],atol=1e-9): raise ValueError(f'Stale prediction/metric file: {track} {key}')
    df=joined.drop(columns=['expected_y','expected_group','expected_metadata']).merge(test[[DOMAIN,*[c for c in dimensions if c!='metadata_status']]],on=DOMAIN,validate='many_to_one')
    df['measurement_edge_provider']=df.measurement_edge_provider.fillna('Unrecognized provider')
    for c in dimensions: df[c]=df[c].fillna('Unknown').astype(str)
    df['outcome']=np.select([(df[TARGET]==0)&(df.prediction==0),(df[TARGET]==0)&(df.prediction==1),(df[TARGET]==1)&(df.prediction==0)],['TN','FP','FN'],default='TP')
    rows=[]
    for track,d in df.groupby('track'):
        rows.append(dict(track=track,dimension='overall',subgroup='all',**summarize(d)))
        for dim in dimensions:
            for group,g in d.groupby(dim,dropna=False): rows.append(dict(track=track,dimension=dim,subgroup=group,**summarize(g)))
        for (sector,region),g in d.groupby(['sector','region']): rows.append(dict(track=track,dimension='sector_region',subgroup=f'{sector} | {region}',**summarize(g)))
    summary=pd.DataFrame(rows); summary.to_csv(out/'subgroup_error_metrics.csv',index=False)
    df[df.outcome.isin(['FP','FN'])].to_csv(out/'holdout_error_rows.csv',index=False)
    combined=summary[summary.track.eq('combined_association')]
    for dim in ['sector','region','measurement_edge_provider']:
        d=combined[combined.dimension.eq(dim)].sort_values('n'); fig,ax=plt.subplots(figsize=(9, max(4,.45*len(d)+1.5)))
        labels=[f'{s} (n={n})'+(' *' if flag else '') for s,n,flag in zip(d.subgroup,d.n,d.small_group)]
        ax.barh(labels,d.error_rate); ax.set(xlim=(0,1),xlabel='Holdout misclassification rate',title=dim.replace('_',' ')+' (* small group)')
        fig.tight_layout(); fig.savefig(out/f'errors_by_{dim}.png',dpi=150); plt.close(fig)
    write_json(out/'error_analysis_notes.json',{'split_sha256':digest(a.out/'split_assignments.csv'),'predictions_sha256':digest(path),'small_group_rule':f'n < {MIN_N} or either class < {MIN_CLASS}','limitations':['Frozen holdout predictions only; descriptive analysis, no tuning.', 'Do not rank sparse subgroups as reliable estimates; missing metrics are undefined.', 'Provider unrecognized does not prove absence of a CDN.', 'Differences may reflect sample composition, metadata errors or snapshot selection; no causal or fairness claim.']})
    print(summary[summary.dimension.eq('overall')][['track','n','tn','fp','fn','tp','accuracy','roc_auc']].to_string(index=False))
    print('Saved error analysis in',out)

if __name__=='__main__':
    main()
