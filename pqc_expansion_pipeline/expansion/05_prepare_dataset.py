import pandas as pd

def run(out):
    df=pd.read_csv(out/'pqc_integrated_200.csv'); features=['sector','country','region','measurement_edge_provider','measurement_is_cdn_fronted','measurement_tranco_rank','measurement_cert_key_alg','measurement_cert_key_bits','measurement_cert_issuer_org','measurement_cert_validity_days']; target='observed_pqc_negotiation'
    df.loc[df[target].notna(),['sample_id','official_domain_candidate','metadata_status',*features,target]].to_csv(out/'ml_preliminary.csv',index=False)
    print('Preliminary labeled rows:',df[target].notna().sum(),'; metadata review required before final training.')
