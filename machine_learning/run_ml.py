"""Run stages 06–11 in order, forwarding optional --root/--input/--out."""
import subprocess, sys
from pathlib import Path
base=Path(__file__).resolve().parent
for name in ['06_data_quality','07_eda','08_preprocessing','09_train_models','10_learning_curve','11_model_evaluation']:
    print('\n=== '+name+' ===',flush=True)
    subprocess.run([sys.executable,'-u',str(base/(name+'.py')),*sys.argv[1:]],check=True)
