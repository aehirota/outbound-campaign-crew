import argparse
import sys

from dotenv import load_dotenv


def main():
    parser = argparse.ArgumentParser(
        description="Generate a 3-touch outbound sequence from an account-research-agent summary.json"
    )
    parser.add_argument("summary_path", help="path to an ARA <domain>.summary.json")
    parser.add_argument("--outdir", default="outputs")
    parser.add_argument("--config", default="", help="alternate config.yaml (used by evals)")
    args = parser.parse_args()

    load_dotenv()

    from flow import CampaignFlow

    flow = CampaignFlow()
    result = flow.kickoff(
        inputs={
            "summary_path": args.summary_path,
            "outdir": args.outdir,
            "config_path": args.config,
        }
    )
    print(result)
    if flow.state.refused:
        print(f"refused: {flow.state.refusal_reason}", file=sys.stderr)


if __name__ == "__main__":
    main()
