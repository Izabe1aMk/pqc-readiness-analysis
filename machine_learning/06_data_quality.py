"""Audit source, labels, missing values, duplicate domains and metadata."""
from common import *

def main():
    a=arguments(__doc__); df=pd.read_csv(a.input,low_memory=False)
    required={DOMAIN,TARGET,'organization_name','metadata_status','measurement_status','measurement_lookup_status','measurement_source_version_id','measurement_pqc_kex_supported','measurement_negotiated_group','measurement_pqc_posture',*RANK,*ORG,*INFRA}
    if missing:=required-set(df.columns): raise ValueError(f'Missing columns: {sorted(missing)}')
    df[DOMAIN]=df[DOMAIN].astype('string').str.strip().str.lower().str.rstrip('.')
    label=pd.to_numeric(df[TARGET],errors='coerce'); present=df[TARGET].notna()
    matched=df.measurement_lookup_status.eq('MATCHED'); version=df.measurement_source_version_id.eq(VERSION)
    if (matched & ~version).any(): raise ValueError('Mixed/missing snapshot versions in matched records')
    kex=df.measurement_pqc_kex_supported.astype('string').str.lower().map({'true':1,'false':0,'1':1,'0':0,'1.0':1,'0.0':0})
    group=df.measurement_negotiated_group.fillna('').astype(str).str.strip()
    posture=df.measurement_pqc_posture.map({'pqc_hybrid':1,'pqc_cnsa2':1,'classical_tls13':0,'legacy_tls':0})
    duplicates=df[DOMAIN].duplicated(keep=False); reasons=pd.Series('',index=df.index,dtype='object')
    def flag(mask,reason): reasons.loc[mask.fillna(False)]+=reason+';'
    flag(df[DOMAIN].isna()|df[DOMAIN].eq(''),'missing_domain')
    flag(duplicates,'duplicate_domain'); flag(~present,'unknown_target')
    flag(present & ~label.isin([0,1]),'invalid_target')
    flag(present & (~matched | ~version | ~df.measurement_status.eq('ok')),'invalid_measurement_provenance')
    flag(present & (~label.eq(kex) | ~label.eq(posture) | group.eq('')),'inconsistent_measurement_label')
    flag(present & label.eq(1) & ~group.str.contains('MLKEM|KYBER',case=False,regex=True),'unexpected_positive_group')
    flag(present & label.eq(0) & group.str.contains('MLKEM|KYBER',case=False,regex=True),'unexpected_classical_group')
    df['quality_exclusion_reason']=reasons; df['metadata_review_flag']=~df.metadata_status.isin(GOOD_METADATA)
    clean=df[reasons.eq('')].copy().reset_index(drop=True); clean[TARGET]=label.loc[reasons.eq('')].astype(int).to_numpy()
    if clean[TARGET].nunique()!=2: raise ValueError('Clean dataset must contain both classes')
    for c in NUMERIC: clean[c]=pd.to_numeric(clean[c],errors='coerce')
    clean.loc[~clean[RANK[0]].between(1,1_000_000),RANK[0]]=np.nan
    for c in NUMERIC[1:]: clean.loc[clean[c]<=0,c]=np.nan
    clean['group_id']=make_groups(clean)
    df.to_csv(a.out/'quality_audit_all.csv',index=False); df[reasons.ne('')].to_csv(a.out/'excluded_rows.csv',index=False); clean.to_csv(a.out/'clean_labeled.csv',index=False)
    pd.DataFrame({'column':df.columns,'missing':df.isna().sum().values,'missing_pct':df.isna().mean().values*100}).to_csv(a.out/'missing_values.csv',index=False)
    summary={'input_rows':len(df),'clean_labeled_rows':len(clean),'excluded_rows':int(reasons.ne('').sum()),'duplicate_domain_rows':int(duplicates.sum()),'unknown_targets':int((~present).sum()),'positive':int(clean[TARGET].sum()),'classical':int((clean[TARGET]==0).sum()),'groups':clean.group_id.nunique(),'metadata_status':clean.metadata_status.value_counts(dropna=False).to_dict(),'exclusions':reasons[reasons.ne('')].value_counts().to_dict(),'input_sha256':digest(a.input),'snapshot':VERSION}
    write_json(a.out/'quality_summary.json',summary); print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
