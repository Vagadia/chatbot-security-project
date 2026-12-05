"""Manually test the two modules together without needing the Flask frontend."""
import argparse
import json

from classifier import classify_message, load_model
from decision import make_decision

parser = argparse.ArgumentParser()
parser.add_argument("message", nargs="?", default="Explain the principle of least privilege.")
args = parser.parse_args()
prediction = classify_message(args.message, model=load_model())
print(json.dumps({**prediction, **make_decision(prediction)}, indent=2))
