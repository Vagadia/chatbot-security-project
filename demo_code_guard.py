"""Test the same security pipeline as Flask without executing submitted code."""
import argparse
import json
from classifier import classify_message, load_model
from decision import make_decision
from code_guard import apply_code_guard, detect_code_risk
from code_ml import classify_code

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('message'); args=parser.parse_args()
    original=make_decision(classify_message(args.message,load_model()))
    final=apply_code_guard(args.message,original)
    print(json.dumps({'original':original,'code_ml':classify_code(args.message), 'code_rule':detect_code_risk(args.message),'final':final},indent=2))
