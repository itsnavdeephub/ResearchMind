"""Model, Variable Config, Evaluation Metric, Statistical Plan & Protocol Builders (Step 5).

Constructs paradigm-aware experimental configurations, task-appropriate metrics,
assumption-checked statistical plans, and 13-stage step-by-step protocols across
empirical ML, comparative, survey, observational, simulation, qualitative, and
mixed-method research designs without inventing benchmarks or significance claims.
"""

from __future__ import annotations

import re
import uuid
from typing import Any

SUPPORTED_RESEARCH_DESIGNS = (
    "Experimental research",
    "Comparative studies",
    "Survey-based research",
    "Observational studies",
    "Simulation-based studies",
    "Qualitative research",
    "Mixed-method research",
)


def classify_experiment_research_design(manuscript: dict[str, Any]) -> dict[str, Any]:
    """Identify the appropriate research design so non-ML studies never get forced ML pipelines."""
    paper_type = str(manuscript.get("paper_type") or "").lower()
    methodology = str(manuscript.get("proposed_methodology") or "").lower()
    domain = str(manuscript.get("domain") or "").lower()
    topic = str(manuscript.get("topic") or "").lower()
    pref_design = str((manuscript.get("writing_preferences") or {}).get("research_design") or "").lower()
    combined = f"{paper_type} {methodology} {domain} {topic} {pref_design}"

    if any(k in combined for k in ("mixed-method", "mixed method", "triangulation")):
        design = "Mixed-method research"
        is_ml = any(m in combined for m in ("classifier", "neural", "regression", "machine learning", "deep learning"))
    elif any(k in combined for k in ("qualitative", "thematic analysis", "phenomenolog", "ethnograph", "grounded theory", "interview")):
        design = "Qualitative research"
        is_ml = False
    elif any(k in combined for k in ("survey", "questionnaire", "likert", "cross-sectional survey")):
        design = "Survey-based research"
        is_ml = False
    elif any(k in combined for k in ("observational", "cohort study", "retrospective clinical", "case-control")):
        design = "Observational studies"
        is_ml = False
    elif any(k in combined for k in ("simulation", "monte carlo", "agent-based model", "finite element", "numerical simulation")):
        design = "Simulation-based studies"
        is_ml = False
    elif any(k in combined for k in ("comparative study", "benchmarking study", "ablation", "compare")):
        design = "Comparative studies"
        is_ml = True
    else:
        design = "Experimental research"
        is_ml = True

    # Detect prediction/retrieval/generative task family when empirical/computational
    def _has_term(terms: tuple[str, ...]) -> bool:
        return any(re.search(rf"\b{re.escape(t)}\b", combined) for t in terms)

    task_family = "qualitative_analytical"
    if design in ("Qualitative research", "Survey-based research", "Observational studies") and not is_ml:
        task_family = design.lower().split()[0]
    elif _has_term(("rag", "retrieval", "reranker", "reranking", "bm25", "vector search", "semantic search", "citation retrieval")):
        task_family = "retrieval"
    elif _has_term(("llm", "large language model", "text generation", "summarization", "generative ai", "dialogue generation")):
        task_family = "generative_language"
    elif _has_term(("regression", "forecasting", "forecast", "continuous prediction", "rmse", "mae")):
        task_family = "regression"
    elif design == "Simulation-based studies":
        task_family = "simulation"
    else:
        task_family = "classification"

    return {
        "research_design": design,
        "is_ml_appropriate": is_ml,
        "task_family": task_family,
    }


def normalize_model_recommendations(
    design_info: dict[str, Any],
    literature_papers: list[dict[str, Any]],
    llm_models: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build structured model/method recommendations clearly tagged as untested candidates."""
    recs: list[dict[str, Any]] = []
    seen: set[str] = set()

    for m in llm_models or []:
        if not isinstance(m, dict):
            continue
        name = str(m.get("name") or m.get("model_name") or "").strip()
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        recs.append({
            "recommendation_id": f"mod_{uuid.uuid4().hex[:8]}",
            "name": name,
            "category": str(m.get("category") or ("Analytical Framework" if not design_info["is_ml_appropriate"] else "Model / Baseline")).strip(),
            "purpose": str(m.get("purpose") or "").strip(),
            "suitability_explanation": str(m.get("suitability_explanation") or m.get("why_suitable") or "").strip(),
            "computational_requirements": str(m.get("computational_requirements") or "Not specified — benchmark resource consumption on researcher hardware").strip(),
            "relevant_literature": m.get("relevant_literature") if isinstance(m.get("relevant_literature"), list) else [],
            "potential_limitations": m.get("potential_limitations") if isinstance(m.get("potential_limitations"), list) else [],
            "alternative_approaches": m.get("alternative_approaches") if isinstance(m.get("alternative_approaches"), list) else [],
            "recommendation_status": "Recommended Candidate (Not Trained or Evaluated)",
            "is_implemented": False,
            "is_evaluated": False,
            "approval_status": "pending",
        })

    # If retrieved literature mentions concrete methods not yet included, add as baseline references
    for paper in (literature_papers or [])[:5]:
        doi = paper.get("doi")
        p_ref = f"{paper.get('title') or 'Literature Paper'}" + (f" ({doi})" if doi else "")
        for method_str in (paper.get("methods") or [])[:2]:
            clean = str(method_str).strip()
            if not clean or clean.lower() in seen or len(clean) < 3:
                continue
            seen.add(clean.lower())
            recs.append({
                "recommendation_id": f"mod_{uuid.uuid4().hex[:8]}",
                "name": clean,
                "category": "Literature Baseline" if design_info["is_ml_appropriate"] else "Literature Analytical Method",
                "purpose": "Reference baseline/method reported in retrieved prior work.",
                "suitability_explanation": f"Appears in retrieved literature ({p_ref}) addressing related problem scope.",
                "computational_requirements": "Depends on reference implementation — verify resource budget.",
                "relevant_literature": [p_ref],
                "potential_limitations": ["Requires adaptation to current manuscript dataset/protocol."],
                "alternative_approaches": [],
                "recommendation_status": "Recommended Baseline (Not Trained or Evaluated)",
                "is_implemented": False,
                "is_evaluated": False,
                "approval_status": "pending",
            })

    if not recs and not design_info["is_ml_appropriate"]:
        recs.append({
            "recommendation_id": f"mod_{uuid.uuid4().hex[:8]}",
            "name": f"{design_info['research_design']} Analytical Protocol",
            "category": "Non-ML Research Methodology",
            "purpose": "Structured qualitative, observational, or survey-based evaluation without forcing ML model training.",
            "suitability_explanation": f"Aligned with {design_info['research_design']} where predictive ML architectures are not required.",
            "computational_requirements": "Standard qualitative coding / statistical spreadsheet or R/Python analysis environment.",
            "relevant_literature": [],
            "potential_limitations": ["Requires explicit coding rubric / sampling frame approval from researcher."],
            "alternative_approaches": ["Mixed-method triangulation if quantitative covariates are collected."],
            "recommendation_status": "Recommended Framework (Not Executed)",
            "is_implemented": False,
            "is_evaluated": False,
            "approval_status": "pending",
        })

    return recs


def build_experimental_configuration(
    manuscript: dict[str, Any],
    hypotheses: list[dict[str, Any]],
    design_info: dict[str, Any],
    llm_config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble IVs, DVs, control variables, and proposed-default parameters requiring researcher approval."""
    ivs: list[dict[str, Any]] = []
    dvs: list[dict[str, Any]] = []
    controls: list[dict[str, Any]] = []
    seen_vars: set[str] = set()

    for hyp in hypotheses:
        for var in hyp.get("variables_involved") or []:
            vname = str(var.get("variable_name") or "").strip()
            if not vname or vname.lower() in seen_vars:
                continue
            seen_vars.add(vname.lower())
            entry = {
                "variable_name": vname,
                "variable_type": var.get("variable_type") or "Control Variable",
                "operational_definition": var.get("operational_definition") or "Needs researcher operational definition",
                "measurement_method": var.get("measurement_method") or "Needs measurement protocol",
                "possible_values_or_scale": var.get("possible_values_or_scale") or "Unspecified",
                "from_hypothesis_id": hyp.get("hypothesis_id"),
            }
            vtype_low = str(entry["variable_type"]).lower()
            if "independent" in vtype_low:
                ivs.append(entry)
            elif "dependent" in vtype_low:
                dvs.append(entry)
            else:
                controls.append(entry)

    cfg = llm_config if isinstance(llm_config, dict) else {}
    is_ml = design_info["is_ml_appropriate"]

    proposed_hyperparams = cfg.get("hyperparameters") if isinstance(cfg.get("hyperparameters"), dict) else (
        {
            "learning_rate": "Proposed default: 1e-4 to 3e-4 (requires researcher tuning)",
            "batch_size": "Proposed default: 16 or 32 depending on VRAM budget",
            "max_epochs": "Proposed default: 50 with early stopping on validation metric",
            "optimizer": "Proposed default: AdamW",
        }
        if is_ml else {"analytical_parameters": "Proposed default: confirm coding rubric / survey strata with researcher"}
    )

    return {
        "configuration_status": "proposed_defaults_require_approval",
        "independent_variables": ivs,
        "dependent_variables": dvs,
        "control_variables": controls,
        "hyperparameters": proposed_hyperparams,
        "training_configuration": cfg.get("training_configuration") or (
            "Stratified training loop with checkpointing on best validation metric; no GPU job auto-launched."
            if is_ml else "Structured data collection / thematic coding workflow (ML training not applicable)."
        ),
        "validation_strategy": cfg.get("validation_strategy") or (
            "Proposed default: 5-fold stratified cross-validation (or domain/camera-disjoint split) with zero data leakage."
            if is_ml else "Proposed default: Dual-coder agreement audit, member checking, or pilot instrument validation."
        ),
        "test_configuration": cfg.get("test_configuration") or "Held-out test split / external evaluation cohort evaluated once after configuration freeze.",
        "random_seeds": cfg.get("random_seeds") or [42, 123, 456],
        "hardware_requirements": cfg.get("hardware_requirements") or (
            "Proposed requirement: GPU workstation (>=16 GB VRAM recommended if training deep architectures); confirm before execution."
            if is_ml else "Standard CPU workstation sufficient."
        ),
        "number_of_experimental_runs": cfg.get("number_of_experimental_runs") or (3 if is_ml else 1),
        "proposed_defaults_notice": "All parameter values, seeds, and splits are proposed defaults requiring explicit researcher review/approval.",
    }


def recommend_evaluation_metrics(
    design_info: dict[str, Any],
    hypotheses: list[dict[str, Any]],
    llm_metrics: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Recommend domain- & hypothesis-appropriate evaluation metrics with definitions and limitations."""
    task = design_info["task_family"]

    # Authoritative task-grounded templates so task mismatch never occurs
    metric_catalog: dict[str, list[dict[str, Any]]] = {
        "classification": [
            {
                "metric_name": "F1-score (Macro / Weighted)",
                "definition": "Harmonic mean of precision and recall across classes.",
                "what_it_measures": "Balanced class-wise precision and sensitivity under potential class imbalance.",
                "limitations": "Threshold-dependent and omits ranking calibration across probability cutoffs.",
            },
            {
                "metric_name": "ROC-AUC",
                "definition": "Area under the Receiver Operating Characteristic curve (TPR vs. FPR).",
                "what_it_measures": "Ranking discrimination ability independent of a single classification threshold.",
                "limitations": "Can appear overly optimistic under severe minority class imbalance.",
            },
            {
                "metric_name": "PR-AUC",
                "definition": "Area under the Precision-Recall curve.",
                "what_it_measures": "Precision vs. recall trade-off focusing specifically on positive/rare class detection.",
                "limitations": "Baseline depends on positive class prevalence across datasets.",
            },
            {
                "metric_name": "Confusion Matrix (and Accuracy / Precision / Recall)",
                "definition": "Class-by-class cross-tabulation of true vs. predicted labels plus derived accuracy, precision, and recall.",
                "what_it_measures": "Exact error breakdown (false positives vs. false negatives) across severity grades.",
                "limitations": "Raw accuracy is misleading when class distributions are skewed.",
            },
        ],
        "regression": [
            {
                "metric_name": "MAE (Mean Absolute Error)",
                "definition": "Mean of absolute differences between predicted and observed continuous values.",
                "what_it_measures": "Average prediction error magnitude in original target units.",
                "limitations": "Weights large outlier errors linearly rather than quadratically.",
            },
            {
                "metric_name": "RMSE & MSE (Root Mean Squared Error / Mean Squared Error)",
                "definition": "Squared and root-squared error averages over predicted continuous outcomes.",
                "what_it_measures": "Error dispersion with strong sensitivity to large residual errors.",
                "limitations": "Sensitive to extreme outliers and scale-dependent.",
            },
            {
                "metric_name": "R-squared (Coefficient of Determination)",
                "definition": "Proportion of variance in the dependent variable explained by the model.",
                "what_it_measures": "Explained variance relative to mean baseline.",
                "limitations": "Increases monotonically with predictors unless adjusted; does not detect bias alone.",
            },
        ],
        "retrieval": [
            {
                "metric_name": "Recall@K & Precision@K",
                "definition": "Fraction of relevant items retrieved in top K results and fraction of top K that are relevant.",
                "what_it_measures": "Coverage and purity of top-K evidence retrieval.",
                "limitations": "Insensitive to rank ordering within the top-K cutoff.",
            },
            {
                "metric_name": "MRR (Mean Reciprocal Rank)",
                "definition": "Average inverse rank of the first relevant retrieved item across queries.",
                "what_it_measures": "How quickly the system surfaces at least one relevant source.",
                "limitations": "Ignores recall of multiple relevant supporting documents after rank 1.",
            },
            {
                "metric_name": "nDCG@K (Normalized Discounted Cumulative Gain)",
                "definition": "Position-discounted graded relevance normalized by ideal ranking at cutoff K.",
                "what_it_measures": "Graded ranking quality placing stronger evidence higher in the top K.",
                "limitations": "Requires graded relevance judgments.",
            },
        ],
        "generative_language": [
            {
                "metric_name": "Task-Specific Faithfulness / Citation Alignment Score",
                "definition": "Fraction of generated statements supported by cited/retrieved source passages.",
                "what_it_measures": "Grounding fidelity and hallucination avoidance.",
                "limitations": "Automated NLI/LLM judges require human audit calibration.",
            },
            {
                "metric_name": "Structured Human Evaluation Protocol (blinded expert rubric)",
                "definition": "Expert Likert or pairwise ratings for accuracy, completeness, and domain coherence.",
                "what_it_measures": "Qualitative scientific utility and semantic adequacy uncaptured by n-gram overlap.",
                "limitations": "Costly to scale; requires reporting inter-annotator agreement (e.g., Krippendorff's alpha / Kappa).",
            },
        ],
        "qualitative": [
            {
                "metric_name": "Inter-Coder Reliability (Cohen's Kappa / Krippendorff's Alpha)",
                "definition": "Chance-corrected agreement between independent qualitative coders on thematic categories.",
                "what_it_measures": "Consistency and rigor of interpretive coding.",
                "limitations": "Does not guarantee external generalizability on its own.",
            },
            {
                "metric_name": "Thematic Saturation & Audit Trail Completeness",
                "definition": "Documentation of point where new data yields no new thematic codes, backed by reflexivity logs.",
                "what_it_measures": "Adequacy of qualitative sample coverage and trustworthiness.",
                "limitations": "Qualitative criterion rather than a numerical benchmark.",
            },
        ],
        "survey": [
            {
                "metric_name": "Cronbach's Alpha / McDonald's Omega (Internal Consistency)",
                "definition": "Reliability coefficient assessing internal consistency of multi-item survey scales.",
                "what_it_measures": "Measurement reliability across questionnaire items.",
                "limitations": "High alpha can occur with redundant items; verify construct validity separately.",
            },
            {
                "metric_name": "Response Rate & Non-Response Bias Check",
                "definition": "Completion fraction and demographic comparison of respondents vs. target sampling frame.",
                "what_it_measures": "Representativeness of survey sample.",
                "limitations": "Requires sampling frame metadata.",
            },
        ],
        "observational": [
            {
                "metric_name": "Adjusted Effect Estimate (Odds Ratio / Hazard Ratio / Standardized Mean Difference with 95% CI)",
                "definition": "Confounder-adjusted association magnitude with confidence interval.",
                "what_it_measures": "Direction, strength, and uncertainty of observed exposure-outcome association.",
                "limitations": "Subject to unmeasured confounding in non-randomized data.",
            },
        ],
        "simulation": [
            {
                "metric_name": "Convergence Error & Sensitivity Indices",
                "definition": "Stability of simulated system outputs across step sizes and parameter perturbations.",
                "what_it_measures": "Numerical reliability and parameter sensitivity.",
                "limitations": "Reflects simulator assumptions; requires real-world validation benchmarks.",
            },
        ],
    }

    selected = list(metric_catalog.get(task, metric_catalog["classification"]))
    seen_names = {m["metric_name"].lower() for m in selected}

    for lm in llm_metrics or []:
        if not isinstance(lm, dict):
            continue
        mname = str(lm.get("metric_name") or "").strip()
        if not mname or mname.lower() in seen_names:
            continue
        seen_names.add(mname.lower())
        selected.append({
            "metric_name": mname,
            "definition": str(lm.get("definition") or "").strip(),
            "why_relevant": str(lm.get("why_relevant") or "").strip(),
            "what_it_measures": str(lm.get("what_it_measures") or "").strip(),
            "limitations": str(lm.get("limitations") or "").strip(),
            "appropriate_for_hypothesis": bool(lm.get("appropriate_for_hypothesis", True)),
            "selection_status": "recommended",
        })

    hyp_ref = "; ".join(str(h.get("hypothesis_id")) for h in hypotheses[:3])
    for item in selected:
        item.setdefault("why_relevant", f"Selected specifically for {design_info['research_design']} ({task}) evaluating {hyp_ref}.")
        item.setdefault("appropriate_for_hypothesis", True)
        item.setdefault("selection_status", "recommended")
        item.setdefault("metric_id", f"met_{uuid.uuid4().hex[:8]}")

    return selected


def plan_statistical_analysis(
    design_info: dict[str, Any],
    hypotheses: list[dict[str, Any]],
    llm_plan: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate an assumption-driven statistical (or qualitative analytical) plan with zero fabricated p-values."""
    design = design_info["research_design"]
    plan_in = llm_plan if isinstance(llm_plan, dict) else {}

    if design == "Qualitative research":
        return {
            "statistical_testing_applicable": False,
            "significance_status": "Not applicable to purely qualitative design; no fabricated p-values.",
            "descriptive_statistics": ["Code frequencies and participant cohort demographics (descriptive counts only)."],
            "hypothesis_tests": [],
            "effect_size_measures": [],
            "multiple_comparison_correction": "Not applicable for inductive qualitative thematic synthesis.",
            "power_and_sample_size_considerations": "Sample adequacy determined by thematic/code saturation criteria documented during coding.",
            "assumptions_and_requirements": [
                "Inter-coder agreement rubric defined before full coding.",
                "Transparent audit trail linking raw quotes to emergent themes.",
            ],
            "rationale": "Qualitative research focuses on interpretive depth rather than parametric hypothesis tests.",
        }

    tests = plan_in.get("hypothesis_tests") if isinstance(plan_in.get("hypothesis_tests"), list) and plan_in.get("hypothesis_tests") else [
        {
            "test_name": "Paired t-test OR Wilcoxon Signed-Rank Test (determined after Shapiro-Wilk normality test)",
            "comparison_type": "Paired comparison across identical folds/test items (Proposed vs. Baseline)",
            "parametric_or_nonparametric": "Parametric (paired t-test) if fold differences are normally distributed; Non-parametric (Wilcoxon signed-rank) otherwise",
            "assumptions": [
                "Paired observations over identical CV folds / test instances.",
                "Normality of paired differences checked via Shapiro-Wilk test before choosing t-test vs. Wilcoxon.",
            ],
            "why_selected": "Directly matches paired baseline-vs-proposed hypothesis comparison on identical test splits without assuming normality blindly.",
        },
        {
            "test_name": "Bootstrap 95% Confidence Intervals (10,000 resamples)",
            "comparison_type": "Interval estimation of primary dependent metrics",
            "parametric_or_nonparametric": "Non-parametric resampling",
            "assumptions": ["Independent and identically distributed test instances (or cluster-bootstrap by patient/document)."],
            "why_selected": "Quantifies uncertainty around point metrics without strong distributional assumptions.",
        },
    ]

    return {
        "statistical_testing_applicable": True,
        "significance_status": "No actual experimental data exists yet — DO NOT report p-values or claim statistical significance.",
        "descriptive_statistics": plan_in.get("descriptive_statistics") or [
            "Mean, standard deviation, median, and interquartile range across repeated runs/folds."
        ],
        "confidence_intervals": plan_in.get("confidence_intervals") or "95% confidence intervals (parametric or cluster-bootstrap).",
        "hypothesis_tests": tests,
        "effect_size_measures": plan_in.get("effect_size_measures") or [
            "Paired Cohen's d (for parametric comparisons) or rank-biserial correlation / Cliff's delta (for non-parametric comparisons)."
        ],
        "multiple_comparison_correction": plan_in.get("multiple_comparison_correction") or (
            "Holm-Bonferroni or Benjamini-Hochberg FDR correction whenever >= 2 hypotheses/baselines are tested simultaneously."
        ),
        "power_and_sample_size_considerations": plan_in.get("power_and_sample_size_considerations") or (
            "Verify minimum detectable effect size and statistical power (target 1 - beta >= 0.80 at alpha = 0.05) relative to actual test-set sample count."
        ),
        "assumptions_and_requirements": plan_in.get("assumptions_and_requirements") or [
            "Check normality and independence assumptions prior to test selection.",
            "Report exact sample sizes (N), effect sizes, and confidence intervals alongside any p-value once executed.",
        ],
    }


def generate_experiment_protocol(
    manuscript: dict[str, Any],
    hypotheses: list[dict[str, Any]],
    design_info: dict[str, Any],
    config: dict[str, Any],
    datasets: list[dict[str, Any]],
    models: list[dict[str, Any]],
    metrics: list[dict[str, Any]],
    stat_plan: dict[str, Any],
    llm_steps: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Build the complete 13-stage step-by-step experiment protocol adapted to the research design."""
    if isinstance(llm_steps, list) and len(llm_steps) >= 13:
        normalized = []
        for idx, st in enumerate(llm_steps[:13], start=1):
            if isinstance(st, dict):
                normalized.append({
                    "step_number": idx,
                    "title": str(st.get("title") or f"Step {idx}").strip(),
                    "instructions": str(st.get("instructions") or st.get("description") or "").strip(),
                })
        if all(s["instructions"] for s in normalized):
            return normalized

    design = design_info["research_design"]
    is_ml = design_info["is_ml_appropriate"]
    obj_text = "; ".join(str(o) for o in (manuscript.get("research_objectives") or [])[:2]) or "Address approved research objectives"
    hyp_text = "; ".join(str(h.get("hypothesis_statement") or "") for h in hypotheses[:2])
    ds_names = ", ".join(d.get("dataset_name", "") for d in datasets[:3]) or "Researcher-verified dataset / study sample"
    mod_names = ", ".join(m.get("name", "") for m in models[:3]) or manuscript.get("proposed_methodology") or "Approved methodology"
    met_names = ", ".join(m.get("metric_name", "") for m in metrics[:4]) or "Approved evaluation metrics"

    return [
        {"step_number": 1, "title": "Research Objective", "instructions": obj_text},
        {"step_number": 2, "title": "Experimental Hypothesis", "instructions": f"[{design}] {hyp_text}"},
        {"step_number": 3, "title": "Dataset Preparation", "instructions": f"Acquire, verify licenses, and audit data quality/splits for: {ds_names}."},
        {"step_number": 4, "title": "Data Preprocessing", "instructions": "Apply deterministic preprocessing/cleaning steps while preventing data leakage across splits." if is_ml else "Standardize instruments, anonymize transcripts/records, and prepare coding sheets."},
        {"step_number": 5, "title": "Baseline Implementation", "instructions": f"Configure comparison baselines / reference condition from: {mod_names}."},
        {"step_number": 6, "title": "Model / Analytical Configuration", "instructions": f"Freeze proposed configuration (status: {config['configuration_status']}); record seeds {config['random_seeds']} and hyperparameters/rubric."},
        {"step_number": 7, "title": "Training / Data Collection Procedure", "instructions": config["training_configuration"]},
        {"step_number": 8, "title": "Validation Procedure", "instructions": config["validation_strategy"]},
        {"step_number": 9, "title": "Testing / Evaluation Procedure", "instructions": config["test_configuration"]},
        {"step_number": 10, "title": "Metric Calculation", "instructions": f"Compute pre-specified evaluation metrics strictly on held-out/verified outputs: {met_names}."},
        {"step_number": 11, "title": "Statistical Analysis", "instructions": (
            f"Run pre-planned statistical tests ({stat_plan['hypothesis_tests'][0]['test_name']}) with {stat_plan['multiple_comparison_correction']}."
            if stat_plan.get("statistical_testing_applicable") and stat_plan.get("hypothesis_tests")
            else "Conduct structured qualitative synthesis, inter-coder check, and triangulation audit."
        )},
        {"step_number": 12, "title": "Results Recording", "instructions": "Record actual measured outputs, error logs, dataset versions, and model versions in Experiment Tracking without fabrication."},
        {"step_number": 13, "title": "Reproducibility Documentation", "instructions": f"Archive exact software environment, commit hash, hardware specs ({config['hardware_requirements']}), and random seeds."},
    ]


def export_protocol_markdown(manuscript: dict[str, Any], experiment: dict[str, Any]) -> str:
    """Export an experiment design & 13-stage protocol as structured Markdown."""
    lines = [
        f"# Experiment Protocol: {experiment.get('experiment_title', 'Untitled Experiment')}",
        f"- **Manuscript:** {manuscript.get('title', '')} (`{manuscript.get('manuscript_id', '')}`)",
        f"- **Experiment ID:** `{experiment.get('experiment_id', '')}`",
        f"- **Research Design:** {experiment.get('experimental_approach', '')}",
        f"- **Approval Status:** {experiment.get('approval_status', 'pending')}",
        f"- **Execution Status:** {experiment.get('execution_status', 'not_executed')}",
        "",
        "## Objective & Hypotheses",
        f"**Objective:** {experiment.get('experiment_objective', '')}",
        "**Related Hypothesis IDs:** " + ", ".join(experiment.get("related_hypothesis_ids") or []),
        "",
        "## Datasets",
    ]
    for ds in experiment.get("dataset_recommendations") or []:
        lines.append(
            f"- **{ds.get('dataset_name')}** [{ds.get('source_origin')} | status={ds.get('selection_status')}] — License: {ds.get('license')}"
        )
    lines.extend(["", "## Recommended Models / Methods (Candidates Only)"])
    for m in experiment.get("model_recommendations") or []:
        lines.append(f"- **{m.get('name')}** ({m.get('category')}) — {m.get('recommendation_status')}")
    lines.extend(["", "## Step-by-Step Experiment Protocol"])
    for st in experiment.get("protocol_steps") or []:
        lines.append(f"{st.get('step_number')}. **{st.get('title')}:** {st.get('instructions')}")
    lines.extend([
        "",
        "## Integrity Notice",
        "- Proposed defaults require researcher approval before execution. No experimental results are fabricated.",
    ])
    return "\n".join(lines)
