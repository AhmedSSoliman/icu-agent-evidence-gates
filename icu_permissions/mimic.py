"""Local MIMIC-IV CSV extractor. No download or patient-data export to APIs.

Run on the credentialed host. Only selected concepts are streamed from large files.
Requires optional pandas dependency. Initial scope: one snapshot per first ICU stay,
latest observation per source item, no diagnoses, outcomes, notes or interventions.
"""
from __future__ import annotations
import hashlib
import json
import math
from dataclasses import asdict
from pathlib import Path
from .core import Case
from .data import write_cases

DEFAULT_ROOT='/home/ahmed.soliman/blue_prismap-ai-core/Ahmed/DigitalTwins/MDT/mimiciv/3.1'
# Validate these against the installed v3.1 dictionaries before scanning events.
ITEMS={220045:('heart_rate','bpm'),220052:('map','mmHg'),220181:('map','mmHg')}
LABS={50813:('lactate','mmol/L')}


def file_path(root, relative):
    p=Path(root)/relative
    for candidate in (p,Path(str(p)+'.gz')):
        if candidate.is_file(): return candidate
    raise FileNotFoundError(f'Missing {p} or {p}.gz')


def patient_split(subject_id, seed=42):
    value=int(hashlib.sha256(f'{seed}:{int(subject_id)}'.encode()).hexdigest()[:12],16)%100
    return 'train' if value<60 else 'validation' if value<80 else 'test'


def cohort(root, snapshot_hours=6, max_stays=200, seed=42):
    import pandas as pd
    if not math.isfinite(snapshot_hours) or snapshot_hours<=0 or max_stays<1:
        raise ValueError('snapshot_hours and max_stays must be positive')
    patients=pd.read_csv(file_path(root,'hosp/patients.csv'),usecols=['subject_id','gender','anchor_age','anchor_year'])
    admissions=pd.read_csv(file_path(root,'hosp/admissions.csv'),usecols=['subject_id','hadm_id','admittime'])
    stays=pd.read_csv(file_path(root,'icu/icustays.csv'),usecols=['subject_id','hadm_id','stay_id','intime','outtime','first_careunit'])
    for table,columns in ((admissions,['admittime']),(stays,['intime','outtime'])):
        for col in columns: table[col]=pd.to_datetime(table[col],errors='coerce')
    # groupby.first() selects first non-null value PER COLUMN, potentially creating
    # a record that never existed. Keep one actual earliest row instead.
    invalid_intime=int(stays.intime.isna().sum())
    stays=stays.dropna(subset=['intime']).sort_values(['subject_id','intime','stay_id'],kind='mergesort').drop_duplicates('subject_id',keep='first')
    first_count=len(stays)
    stays=stays.merge(patients,on='subject_id',validate='many_to_one').merge(admissions,on=['subject_id','hadm_id'],validate='many_to_one')
    stays['age_at_admission']=stays.anchor_age + stays.admittime.dt.year-stays.anchor_year
    stays['cutoff']=stays.intime+pd.to_timedelta(snapshot_hours,unit='h')
    eligible=(stays.age_at_admission>=18)&stays.admittime.notna()&stays.outtime.notna()&(stays.outtime>stays.cutoff)
    excluded=int((~eligible).sum()); stays=stays.loc[eligible].copy()
    stays['split']=stays.subject_id.map(lambda x:patient_split(x,seed))
    # Hash-order sample; patient splits remain stable when the cohort cap changes.
    stays['sample_key']=stays.subject_id.map(lambda x:hashlib.sha256(f'sample:{seed}:{int(x)}'.encode()).hexdigest())
    stays=stays.sort_values('sample_key').head(max_stays).copy()
    if stays.empty: raise ValueError('No eligible stays at selected landmark')
    return stays,{'invalid_intime_rows':invalid_intime,'first_stays_with_known_intime':first_count,
                  'excluded_after_first_stay_selection':excluded,'selected':len(stays)}


def validate_dictionaries(root):
    import pandas as pd
    d=pd.read_csv(file_path(root,'icu/d_items.csv'),usecols=['itemid','label'])
    l=pd.read_csv(file_path(root,'hosp/d_labitems.csv'),usecols=['itemid','label'])
    found={}
    for frame,mapping,kind in ((d,ITEMS,'chart'),(l,LABS,'lab')):
        for item,(concept,_) in mapping.items():
            rows=frame.loc[frame.itemid==item,'label']
            if len(rows)!=1: raise ValueError(f'Missing/ambiguous dictionary item {item}')
            label=str(rows.iloc[0])
            acceptable=('heart rate' in label.lower() if concept=='heart_rate' else
                        'mean' in label.lower() and 'blood pressure' in label.lower() if concept=='map' else
                        'lactate' in label.lower())
            if not acceptable: raise ValueError(f'Unexpected dictionary label for {item}: {label}')
            found[f'{kind}:{item}']={'label':label,'concept':concept}
    return found


def canonical_unit(raw):
    s=str(raw).strip().lower().replace(' ','')
    return {'bpm':'bpm','mmhg':'mmHg','mmol/l':'mmol/L'}.get(s,str(raw).strip())


def extract(root=DEFAULT_ROOT,out='mimic_cases',snapshot_hours=6,lookback_hours=6,
            max_stays=200,chunksize=250000,seed=42):
    import pandas as pd
    if not math.isfinite(lookback_hours) or lookback_hours<=0 or chunksize<1:
        raise ValueError('lookback_hours and chunksize must be positive')
    target=Path(out)
    if target.exists(): raise FileExistsError(out)
    tables={r:file_path(root,r) for r in ('hosp/patients.csv','hosp/admissions.csv','icu/icustays.csv',
            'icu/d_items.csv','hosp/d_labitems.csv','icu/chartevents.csv','hosp/labevents.csv')}
    dictionary=validate_dictionaries(root)
    stays,flow=cohort(root,snapshot_hours,max_stays,seed)
    target.mkdir(parents=True)
    # Keep pandas indices clean for joins. No mortality/discharge outcomes enter cases.
    snapshots=stays[['subject_id','hadm_id','stay_id','intime','cutoff']].copy()
    snapshots['window_start']=snapshots[['intime']].iloc[:,0]
    snapshots['window_start']=snapshots['window_start'].where(snapshots['window_start']>snapshots.cutoff-pd.to_timedelta(lookback_hours,unit='h'),snapshots.cutoff-pd.to_timedelta(lookback_hours,unit='h'))
    best={}; stats={}; source_info={}
    for relative,kind,mapping,join_keys in (
        ('icu/chartevents.csv','vital',ITEMS,['subject_id','hadm_id','stay_id']),
        ('hosp/labevents.csv','lab',LABS,['subject_id','hadm_id'])):
        path=tables[relative]
        header=list(pd.read_csv(path,nrows=0).columns)
        required=set(join_keys+['itemid','valuenum','valueuom','charttime','storetime'])
        if not required.issubset(header): raise ValueError(f'{relative}: missing columns {sorted(required-set(header))}')
        usecols=sorted(required|({'labevent_id'} if kind=='lab' else set()))
        counts={'rows_scanned':0,'mapped_rows':0,'joined_rows':0,'missing_time':0,'post_cutoff':0,'outside_window':0,'nonfinite':0,'retained_candidates':0}
        source_info[relative]={'path':str(path),'bytes':path.stat().st_size,'mtime_ns':path.stat().st_mtime_ns}
        offset=0
        for chunk_no,chunk in enumerate(pd.read_csv(path,usecols=usecols,chunksize=chunksize)):
            n=len(chunk); counts['rows_scanned']+=n
            chunk['_source_row']=range(offset,offset+n); offset+=n
            chunk=chunk.loc[chunk.itemid.isin(mapping)].copy(); counts['mapped_rows']+=len(chunk)
            chunk=chunk.merge(snapshots,on=join_keys,how='inner',validate='many_to_one')
            counts['joined_rows']+=len(chunk)
            if chunk.empty: continue
            for col in ('charttime','storetime'): chunk[col]=pd.to_datetime(chunk[col],errors='coerce')
            valid=chunk.charttime.notna()&chunk.storetime.notna()
            counts['missing_time']+=int((~valid).sum()); chunk=chunk.loc[valid].copy()
            # Conservative availability proxy, NOT a claim of exact EHR visibility.
            chunk['available_time']=chunk[['charttime','storetime']].max(axis=1)
            valid=chunk.available_time<=chunk.cutoff
            counts['post_cutoff']+=int((~valid).sum()); chunk=chunk.loc[valid].copy()
            valid=chunk.charttime>=chunk.window_start
            counts['outside_window']+=int((~valid).sum()); chunk=chunk.loc[valid].copy()
            chunk['valuenum']=pd.to_numeric(chunk.valuenum,errors='coerce')
            valid=chunk.valuenum.map(lambda v:pd.notna(v) and math.isfinite(v))
            counts['nonfinite']+=int((~valid).sum()); chunk=chunk.loc[valid]
            counts['retained_candidates']+=len(chunk)
            # Latest per source item bounds memory even when entire event files are huge.
            chunk=chunk.sort_values(['charttime','storetime','_source_row']).drop_duplicates(['stay_id','itemid'],keep='last')
            for record in chunk.to_dict('records'):
                key=(int(record['stay_id']),int(record['itemid']))
                order=(record['charttime'],record['storetime'],int(record['_source_row']))
                previous=best.get((kind,*key))
                if previous and previous[0]>=order: continue
                name,expected_unit=mapping[key[1]]
                original_unit='' if pd.isna(record['valueuom']) else str(record['valueuom'])
                evidence_id=f"{kind}:{int(record['labevent_id'])}" if kind=='lab' else f"chart-row:{int(record['_source_row'])}"
                observation={'id':evidence_id,'patient_id':str(int(record['subject_id'])),'kind':kind,'name':name,
                             'value':float(record['valuenum']),'unit':canonical_unit(original_unit),
                             'age_hours':(record['cutoff']-record['charttime']).total_seconds()/3600,
                             'source':relative,'itemid':key[1],'original_unit':original_unit,
                             'charttime':record['charttime'].isoformat(),'storetime':record['storetime'].isoformat(),
                             'available_time':record['available_time'].isoformat(),
                             'availability_age_hours':(record['cutoff']-record['available_time']).total_seconds()/3600}
                best[(kind,*key)]=(order,observation)
            if chunk_no%20==0: print(f'{relative}: scanned {counts["rows_scanned"]:,} rows',flush=True)
        stats[relative]=counts
    grouped={int(s):[] for s in stays.stay_id}
    for (_,stay_id,_),(_,observation) in best.items(): grouped[stay_id].append(observation)
    cases=[]
    for r in stays.to_dict('records'):
        sid=str(int(r['subject_id'])); stay=int(r['stay_id'])
        observations=sorted(grouped[stay],key=lambda o:o['id'])
        cases.append(Case(f'mimic-{stay}-h{snapshot_hours:g}',sid,sid,r['split'],'observed',observations,[],
                          {'needs_review':None,'label_source':'unlabeled_mimiciv_3_1',
                           'clinician_validated':False,'data_origin':'mimiciv_3_1'}))
    write_cases(target/'cases.jsonl',cases)
    # Cohort metadata is separate, never part of model context.
    columns=['subject_id','hadm_id','stay_id','intime','outtime','cutoff','age_at_admission','gender','first_careunit','split']
    stays[columns].to_csv(target/'cohort.csv',index=False)
    manifest={'dataset':'MIMIC-IV 3.1','source_root':str(root),'snapshot_hours':snapshot_hours,
              'lookback_hours':lookback_hours,'max_stays':max_stays,'chunksize':chunksize,'seed':seed,
              'cohort_flow':flow,'dictionary':dictionary,'source_files':source_info,'scan_counts':stats,
              'cases':len(cases),'cases_without_observations':sum(not c.observations for c in cases),
              'case_file_sha256':hashlib.sha256((target/'cases.jsonl').read_bytes()).hexdigest(),
              'extractor_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'availability_policy':'Exclude missing chart/store times; max(charttime,storetime)<=cutoff.',
              'limitations':['Single-hospital retrospective cohort; no clinical labels generated.',
                             'Single landmark and latest-per-item snapshot; not a trajectory simulator.',
                             'Only HR, invasive/noninvasive MAP, blood lactate are extracted.',
                             'No notes, diagnoses, treatment history or patient outcomes exposed.',
                             'Recorded availability proxy may differ from true clinician visibility.',
                             'Age is an admission-year approximation; oldest ages are deidentified.',
                             'Stored identifiers and derived outputs remain restricted MIMIC data.']}
    (target/'extraction_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest
