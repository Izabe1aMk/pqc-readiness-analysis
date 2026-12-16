"""Nested training-group subsets with fixed validation folds, no test-set scoring."""
from common import *
from importlib import import_module
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
make_model=import_module('09_train_models').make_model

def main():
    a=arguments(__doc__); train,_=load_splits(a); folds=cv_splits(train); winners=selected_models(a); rows=[]
    for track,info in winners.items():
        feats=info['features']; name=info['model']
        for fold,(tr,va) in enumerate(folds,1):
            pool = train.iloc[tr]
            val = train.iloc[va]
            groups = np.array(pool.group_id.unique(), dtype=object, copy=True)
            np.random.default_rng(SEED + fold).shuffle(groups)
            for fraction in [.2,.4,.6,.8,1.0]:
                subset=pool[pool.group_id.isin(groups[:max(1,int(np.ceil(len(groups)*fraction)))])]
                if subset[TARGET].nunique()!=2: continue
                model=make_model(name,feats); model.fit(subset[feats],subset[TARGET])
                rows.append(dict(track=track,model=name,fold=fold,fraction=fraction,n_train=len(subset),training_auc=roc_auc_score(subset[TARGET],model.predict_proba(subset[feats])[:,1]),validation_auc=roc_auc_score(val[TARGET],model.predict_proba(val[feats])[:,1])))
        print('Learning curve:',track,flush=True)
    detail=pd.DataFrame(rows); detail.to_csv(a.out/'learning_curve_folds.csv',index=False)
    summary=detail.groupby(['track','fraction']).agg(n_train_mean=('n_train','mean'),folds=('fold','nunique'),train_mean=('training_auc','mean'),validation_mean=('validation_auc','mean'),validation_sd=('validation_auc','std')).reset_index()
    summary.to_csv(a.out/'learning_curve_summary.csv',index=False)
    for track,d in summary.groupby('track'):
        fig,ax=plt.subplots(figsize=(8,5)); x=d.n_train_mean.to_numpy(); y=d.validation_mean.to_numpy(); sd=d.validation_sd.fillna(0).to_numpy()
        ax.plot(x,d.train_mean,marker='o',label='Training ROC-AUC'); ax.plot(x,y,marker='o',label='Validation ROC-AUC')
        ax.fill_between(x,np.maximum(0,y-sd),np.minimum(1,y+sd),alpha=.18,label='±1 fold SD')
        ax.set(xlabel='Mean training rows',ylabel='ROC-AUC',title=track.replace('_',' '),ylim=(0.0,1.02)); ax.legend(); fig.tight_layout(); fig.savefig(a.out/f'learning_curve_{track}.png',dpi=150); plt.close(fig)
    print('Learning curves are exploratory; model selection uses the same CV folds. Fold SD is not a confidence interval. A plateau does not prove representativeness.')
if __name__=='__main__': main()
