"""Fixed grouped holdout and fold-local imputation, scaling and encoding."""
from common import *
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

def preprocessor(features):
    num=[c for c in features if c in NUMERIC]; cat=[c for c in features if c not in NUMERIC]; steps=[]
    if num: steps.append(('numeric',Pipeline([('impute',SimpleImputer(strategy='median',add_indicator=True)),('scale',StandardScaler())]),num))
    if cat: steps.append(('category',Pipeline([('impute',SimpleImputer(strategy='constant',fill_value='Unknown')),('encode',OneHotEncoder(handle_unknown='ignore',min_frequency=3,sparse_output=False))]),cat))
    return ColumnTransformer(steps,remainder='drop')

def main():
    a=arguments(__doc__); df=pd.read_csv(a.out/'clean_labeled.csv',low_memory=False)
    summary=json.loads((a.out/'quality_summary.json').read_text(encoding='utf-8'))
    if summary['input_sha256']!=digest(a.input): raise ValueError('Input changed; rerun quality audit')
    tr,te=cv_splits(df,5)[0]
    split=df[[DOMAIN,'group_id']].copy(); split['split']='train'; split.loc[te,'split']='test'; split.to_csv(a.out/'split_assignments.csv',index=False)
    train=df.iloc[tr]; test=df.iloc[te]
    m={'seed':SEED,'input_sha256':digest(a.input),'clean_sha256':digest(a.out/'clean_labeled.csv'),'split_sha256':digest(a.out/'split_assignments.csv'),'train_rows':len(train),'test_rows':len(test),'train_groups':train.group_id.nunique(),'test_groups':test.group_id.nunique(),'train_classes':train[TARGET].value_counts().to_dict(),'test_classes':test[TARGET].value_counts().to_dict(),'feature_sets':FEATURES,'grouping_limit':'Exact normalized names, QIDs and hosts; not full ownership resolution.'}
    write_json(a.out/'split_manifest.json',m); print(json.dumps(m,indent=2)); print('Encoders and scalers fitted only inside training folds.')
if __name__=='__main__': main()
