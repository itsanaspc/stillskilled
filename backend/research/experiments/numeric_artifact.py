from math import isfinite
from struct import pack, unpack

from research.pipeline.contracts import CATEGORICAL, FLAGS, NUMERIC, PREDICTOR_NAMES, PipelineError
from research.pipeline.splitting import audit_features

ARTIFACT_FORMAT = "numeric-regression-json-v1"


def tree_data(tree):
    return [
        [
            int(tree.feature[index]),
            float(tree.threshold[index]),
            int(tree.children_left[index]),
            int(tree.children_right[index]),
            float(tree.value[index, 0, 0]),
        ]
        for index in range(tree.node_count)
    ]


def freeze_model(model, algorithm):
    preprocessing = model.named_steps["preprocessing"].named_transformers_
    numeric = preprocessing["numeric"].named_steps
    scaler = numeric["standardscaler"]
    regression = model.named_steps["regression"]
    if algorithm == "ridge":
        calculation = {
            "kind": "linear",
            "bias": float(regression.intercept_),
            "weights": regression.coef_.tolist(),
        }
    else:
        if algorithm == "random_forest":
            estimators = regression.estimators_
            bias, factor = 0.0, 1 / len(estimators)
        elif algorithm == "gradient_boosting":
            estimators = regression.estimators_[:, 0]
            bias = float(regression.init_.constant_[0, 0])
            factor = float(regression.learning_rate)
        else:
            raise PipelineError("Unsupported numeric artifact algorithm.")
        calculation = {
            "kind": "tree_sum",
            "bias": bias,
            "factor": factor,
            "trees": [tree_data(item.tree_) for item in estimators],
        }
    return {
        "format": ARTIFACT_FORMAT,
        "feature_order": list(PREDICTOR_NAMES),
        "medians": numeric["simpleimputer"].statistics_.tolist(),
        "centers": scaler.mean_.tolist(),
        "scales": scaler.scale_.tolist(),
        "categories": [group.tolist() for group in preprocessing["categorical"].categories_],
        "calculation": calculation,
    }


def checked_number(value):
    if type(value) not in (int, float) or abs(value) > 1e12 or not isfinite(value):
        raise PipelineError("Invalid numeric artifact value.")
    return float(value)


def vector(values, length):
    if not isinstance(values, list) or len(values) != length:
        raise PipelineError("Invalid numeric artifact vector.")
    return [checked_number(value) for value in values]


def tree_value(tree, inputs):
    if not isinstance(tree, list) or not 1 <= len(tree) <= 2047:
        raise PipelineError("Invalid numeric tree size.")
    index = 0
    for _ in range(16):
        node = tree[index]
        feature, threshold, left, right, leaf = vector(node, 5)
        if left == right == -1:
            return leaf
        if not (
            feature.is_integer()
            and 0 <= feature < len(inputs)
            and left.is_integer()
            and index < left < len(tree)
            and right.is_integer()
            and index < right < len(tree)
        ):
            raise PipelineError("Invalid numeric tree reference.")
        index = int(left if inputs[int(feature)] <= threshold else right)
    raise PipelineError("Numeric tree exceeds the supported depth.")


def predict_numeric(artifact, features):
    if (
        artifact.get("format") != ARTIFACT_FORMAT
        or artifact.get("feature_order") != list(PREDICTOR_NAMES)
        or audit_features(tuple(features))
    ):
        raise PipelineError("Numeric artifact feature schema is incompatible.")
    medians = vector(artifact["medians"], len(NUMERIC))
    centers = vector(artifact["centers"], len(NUMERIC))
    scales = vector(artifact["scales"], len(NUMERIC))
    inputs = []
    for name, median_value, center, scale in zip(NUMERIC, medians, centers, scales, strict=True):
        value = features[name]
        if scale <= 0:
            raise PipelineError("Invalid numeric scale.")
        inputs.append(((median_value if value is None else checked_number(value)) - center) / scale)
    inputs.extend(checked_number(features[name]) for name in FLAGS)
    categories = artifact["categories"]
    if not isinstance(categories, list) or len(categories) != len(CATEGORICAL):
        raise PipelineError("Invalid numeric artifact categories.")
    for name, values in zip(CATEGORICAL, categories, strict=True):
        if (
            not isinstance(values, list)
            or not 1 <= len(values) <= 100
            or not all(isinstance(item, str) for item in values)
        ):
            raise PipelineError("Invalid numeric artifact category values.")
        inputs.extend(float(features[name] == item) for item in values)
    method = artifact["calculation"]
    bias = checked_number(method["bias"])
    if method["kind"] == "linear":
        weights = vector(method["weights"], len(inputs))
        return checked_number(
            bias + sum(weight * value for weight, value in zip(weights, inputs, strict=True))
        )
    if (
        method["kind"] == "tree_sum"
        and isinstance(method.get("trees"), list)
        and 1 <= len(method["trees"]) <= 100
    ):
        float32 = [unpack("f", pack("f", checked_number(value)))[0] for value in inputs]
        return checked_number(
            bias
            + checked_number(method["factor"])
            * sum(tree_value(tree, float32) for tree in method["trees"])
        )
    raise PipelineError("Invalid numeric regression representation.")
