"""Show summary metrics by architecture and by ablation variant."""
import json
import sys


def show(path, keyname):
    d = json.load(open(path))
    print(f"\n=== {path} ===")
    for name, m in d.items():
        print(f"{name}: n={m['n']} abst_acc={m['abstention_accuracy']} "
              f"recall@k={m['recall_at_k_mean']} ref_recall={m['reference_recall_mean']} "
              f"cit_prec={m['citation_precision_mean']} unsup_rate={m['unsupported_claim_rate']} "
              f"retries={m['retry_count_mean']} ret_ms={m['retrieval_ms_mean']:.0f} "
              f"gen_ms={m['generation_ms_mean']:.0f} claims={m['claims_supported']}/{m['claims_total']}")


show("evaluation/results/summary_metrics.json", "architecture")
show("evaluation/results/ablation_metrics.json", "variant")
