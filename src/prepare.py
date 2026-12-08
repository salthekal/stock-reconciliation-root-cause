"""Load the real Online Retail II data (UCI, 1,067,371 lines, Dec 2009 - Dec 2011).

The raw file is not stored in this repo (about 90 MB). This script gets it from the
R data package github.com/allanvc/onlineretail2 (a copy of UCI dataset 502) and writes the
smaller extracts used by the analysis to data/.
Usage: python prepare.py [path/to/onlineretail2.rda]
"""
import os
import subprocess
import sys
import pandas as pd
import pyreadr

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
os.makedirs(DATA, exist_ok=True)

rda = sys.argv[1] if len(sys.argv) > 1 else os.path.join(DATA, "raw", "onlineretail2", "data", "onlineretail2.rda")
if not os.path.exists(rda):
    subprocess.run(["git", "clone", "--depth", "1", "https://github.com/allanvc/onlineretail2",
                    os.path.join(DATA, "raw", "onlineretail2")], check=True)
df = pyreadr.read_r(rda)["onlineretail2"]
df.to_pickle(os.path.join(DATA, "raw", "online_retail_ii.pkl"))
print(df.shape, df.InvoiceDate.min(), df.InvoiceDate.max())
