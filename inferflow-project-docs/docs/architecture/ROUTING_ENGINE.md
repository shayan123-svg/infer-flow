# Routing Engine Specification

## 1. Purpose

Select an eligible model for a request according to explicit hard constraints and a configurable scoring policy. The engine must be deterministic by default and explain every decision.

## 2. Inputs

- Task/request metadata: task type, requested output format, estimated complexity, context size.
- Hard constraints: allowed providers/models, max estimated cost, latency target, required capabilities, context window, region/privacy restrictions.
- Policy: strategy, weights, fallback behavior, allowed agentic assistance.
- Model registry: capabilities, context window, supported modalities, enabled state.
- Observations: recent success rate, latency distribution, provider health.
- Pricing: versioned price snapshot with source and timestamp.

Do not infer unsupported model capabilities. Unknown values must be represented as unknown, not assumed true.

## 3. Pipeline

1. Validate request and policy.
2. Build candidate set from enabled registered models.
3. Apply hard capability constraints.
4. Apply provider allow/deny rules.
5. Apply context and output-token constraints.
6. Apply privacy/region constraints if configured.
7. Exclude unhealthy/cooldown models unless controlled probe is enabled.
8. Estimate cost and latency where data exists.
9. Score remaining candidates.
10. Select candidate and persist explanation.
11. Optionally ask agent for recommendation for complex/ambiguous cases.
12. Validate agent recommendation against candidate set and all hard constraints.

## 4. Score

A conceptual score:

`score(model) = w_quality * quality_norm - w_cost * cost_norm - w_latency * latency_norm + w_reliability * reliability_norm`

All normalized values must have documented ranges and missing-data behavior. Weights must be validated, non-negative where appropriate, and normalized or interpreted consistently.

Do not compare raw dollars, milliseconds and percentages directly. Do not use fabricated quality scores. Quality can come from a benchmark dataset, task-specific evaluation or an explicitly marked operator-supplied rating.

If a signal is missing, use a documented fallback (e.g. neutral value with confidence penalty) or exclude the model for policies that require the signal. Store confidence and data freshness.

## 5. Strategies

- `cheapest`: minimize estimated cost among eligible models.
- `fastest`: minimize measured latency among eligible models.
- `quality_first`: maximize benchmark quality among eligible models.
- `balanced`: weighted score.
- `custom`: operator-defined validated weights.

## 6. Cost model

Store pricing as a versioned snapshot:
- provider/model identifier;
- input token price;
- output token price;
- currency and unit;
- effective date;
- source URL/name;
- fetched/entered timestamp;
- whether price is verified or operator supplied.

Estimated cost must be labeled estimated. Provider-reported usage and billing data should be retained separately. Never present estimates as actual charges.

## 7. Latency and reliability

Use rolling observations with minimum sample thresholds. Record p50/p95 and sample count; avoid overreacting to one request. Consider recency and confidence. Separate provider latency from gateway overhead.

## 8. Agentic routing

LangGraph is optional and only used for requests flagged as complex or when policy explicitly requests it.

Suggested graph:
- `classify_request`
- `collect_candidate_context`
- `recommend_strategy`
- `recommend_model`
- `validate_recommendation`
- `execute_or_fallback`

Agent output is structured and limited to known candidate IDs and supported strategies. It cannot set arbitrary URLs, credentials, headers or tools. If agent times out, returns invalid output, or proposes an ineligible model, use deterministic routing.

## 9. Evaluation

Maintain a fixed, versioned evaluation dataset. Compare:
- deterministic baseline;
- agent-assisted routing;
- each policy strategy.

Measure task success/quality, cost, latency, routing validity, fallback frequency and agent overhead. Report confidence/sample size. Do not claim improved quality or savings without evidence.

## 10. Acceptance tests

- Hard constraints always respected.
- Same inputs and same policy/observations produce same deterministic decision.
- Empty candidate set returns a normalized no-eligible-model error.
- Unknown capability is not treated as supported.
- Agent cannot select outside supplied candidate IDs.
- Agent timeout safely falls back.
- Decision explanation includes policy version and rejection reasons.
