"""Issue a development token.

    python3 -m claims_management.tokens --user adj-1 --role adjuster
"""
import argparse

from .auth import ROLES, issue_token
from .config import load_settings

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--user", required=True)
    parser.add_argument("--role", required=True, choices=sorted(ROLES))
    parser.add_argument("--minutes", type=int, default=60)
    args = parser.parse_args()
    print(issue_token(load_settings().jwt_secret, args.user, args.role, args.minutes))
