"""Score preselected models on the held-out model-development test set."""
from common import *
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import ConfusionMatrixDisplay, RocCurveDisplay

def main():
    a=arguments(__doc__); train,test=load_splits(a); winners=selected_models(a); rows=[]; predictions=[]
    prior=train[TARGET].mean(); y=test[TARGET]
    rows.append(dict(track='baseline',model='majority',subset='all',n=len(y),positive=int(y.sum()),**scores(y,np.full(len(y),int(prior>=.5)),np.full(len(y),prior))))
    fig,ax=plt.subplots(figsize=(7,6))
    for track,info in winners.items():
        # Only load trusted model files created by stage 09.
        model=joblib.load(a.out/'models'/f'{track}.joblib'); feats=info['features']; p=model.predict_proba(test[feats])[:,1]; pred=model.predict(test[feats])
        output=test[[DOMAIN,'group_id','metadata_status',TARGET]].copy(); output['track']=track; output['probability']=p; output['prediction']=pred; predictions.append(output)
        masks={'all':np.ones(len(test),dtype=bool),'stronger_metadata':test.metadata_status.isin(GOOD_METADATA).to_numpy()}
        if 'measurement_www_fallback_used' in test: masks['no_www_fallback']=test.measurement_www_fallback_used.astype(str).str.lower().eq('false').to_numpy()
        for subset,mask in masks.items():
            if not mask.sum(): continue
            rows.append(dict(track=track,model=info['model'],subset=subset,n=int(mask.sum()),positive=int(y[mask].sum()),**scores(y[mask],pred[mask],p[mask])))
        RocCurveDisplay.from_predictions(y,p,name=track,ax=ax)
        f,ax2=plt.subplots(figsize=(5,4)); ConfusionMatrixDisplay.from_predictions(y,pred,labels=[0,1],ax=ax2,colorbar=False)
        ax2.set_title(track.replace('_',' ')); f.tight_layout(); f.savefig(a.out/f'confusion_{track}.png',dpi=150); plt.close(f)
    ax.plot([0,1],[0,1],'--',label='Chance'); ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(a.out/'holdout_roc.png',dpi=150); plt.close(fig)
    results=pd.DataFrame(rows); results.to_csv(a.out/'holdout_metrics.csv',index=False); pd.concat(predictions,ignore_index=True).to_csv(a.out/'holdout_predictions.csv',index=False)
    print(results[results.subset.eq('all')][['track','model','n','accuracy','balanced_accuracy','f1','roc_auc']].to_string(index=False))
    print('Do not tune models using holdout scores. Prior descriptive analysis of the full sample means this is not blind external validation.')
if __name__=='__main__': main()
