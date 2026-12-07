# Phase 4 brief: Final Presentation

Transcribed from the organizers' brief ("Phase 4: Final Presentation", by Bruno Chavez, Nov 23, 2026) and the final-submission e-mail. **Applebee's Challenge presentations: Monday, December 7, 2026.** Winners are announced December 11.

## Objective

Phase 4 brings together the strongest elements of Phase 1 (EDA), Phase 2 (Pipeline) and Phase 3 (Structured Pitch) into one clear, evidence-based presentation: the problem, the data, the technical solution, the key findings and the recommended outcome, as one story from exploration to implementation to insight. The goal is to explain why the work matters, how it works, and what action should be taken based on the results.

- Phase 1 established the understanding of the dataset, cleaning steps, early patterns and strongest insights.
- Phase 2 demonstrated a working Databricks pipeline: transformations, data quality controls and business value.
- Phase 3 clarified the proposed solution: problem, scope, assumptions, expected outcome and final delivery direction.
- **Phase 4 combines all of it into one polished presentation and must include every idea presented in Phase 3.**

## Deliverables

1. **GitHub repository** with the final product, following the defined repository structure, with the technical documentation needed to understand and use the solution.
2. **Submission:** the repository through the organizers' form, **once per team**, before the presentation slot.
3. **Pitch presentation:** 5 minutes to present + 5 minutes of feedback and questions. A business pitch covering the problem, the data and pipeline, the solution, the evidence behind it, and the recommendation and its expected impact.
4. Supporting evidence from analysis, pipeline outputs and the proposed solution; a clear recommendation or final outcome.

Reminders: every team member is present and has a clear speaking role; claims are backed by visuals, metrics and outputs from the analysis and pipeline.

## Recommended presentation structure

1. Opening and problem statement (business problem, audience, why it matters)
2. Dataset and analytical context (dataset, important variables, preparation, what had to be understood first)
3. Pipeline and technical approach (data flow, major transformations, quality checks, decisions that made it reliable)
4. Solution or proposed approach (concept, features, how it addresses the problem)
5. Key findings and evidence (metrics, trends, comparisons, outputs)
6. Recommendation and impact (recommended action, expected value, why it matters)
7. Questions and discussion

## Guidelines

Business pitch; clear visuals, metrics, tables or outputs; one story connecting problem, pipeline, solution and recommendation; evidence from the dataset and final outputs; all members participate; avoid technical detail that does not improve understanding; practice transitions.

## Rubric (each criterion 1–4)

| Criterion | Excellent (4) |
|---|---|
| Problem Definition & Story | Clearly frames the problem, audience and why the work matters, with a compelling, well-structured story |
| Data Understanding & Analysis | Strong understanding of the dataset, preparation, analysis and the meaning of key findings |
| Pipeline & Technical Execution | Clearly explains a reliable end-to-end pipeline, major transformations and technical decisions that support the outcome |
| Solution Quality & Feasibility | A clear, well-reasoned solution that directly addresses the problem and is realistic to deliver |
| Evidence, Visuals & Business Value | Strong evidence, clear visuals and convincing business value supporting the final recommendation |
| Team Delivery & Communication | All members contribute clearly, smooth transitions, confident answers to questions |

Lower levels: Good (3) = clear with minor gaps; Developing (2) = partial or uneven; Needs Improvement (1) = unclear or missing.

## What we committed to in Phase 3 (Nov 19) and where it is

| Phase 3 commitment | Where it is now |
|---|---|
| 01 Review cases: signals vs median + example receipts for each review-first employee and top store | `gold.mv_review_cases`, `gold.mv_review_case_receipts`; dashboard page 3 |
| 02 Dollars at risk: excess void, discount and comp $ above the chain median, per store and employee | `gold.mv_dollars_at_risk` (stores), `excess_*` columns in `gold.mv_review_cases` (employees); dashboard pages 1–3 |
| 03 Score sanity check: scores of employees who later left (HR "Deleted") vs active staff | `gold.mv_score_sanity_check`; dashboard page 5 |
| 04 Munster deep dive: void reasons, who voids, who approves, cash vs card, month by month | `gold.mv_store_void_profile`, `gold.mv_store_void_reasons` (every store; Munster by default); dashboard page 4 |
| If time allows: Genie Q&A | Genie space on the gold tables (workspace) |
| If time allows: employee–manager approval pairs | `gold.mv_approval_pairs`; dashboard page 5 |
| If time allows: anomaly model | Not built: no labels to train or check it; the sanity check shows which signals carry information first |
