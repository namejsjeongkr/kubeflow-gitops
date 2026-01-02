"""
Example training pipeline for Kubeflow.

This is a sample pipeline demonstrating how to structure
a machine learning training workflow in Kubeflow Pipelines.
"""

from kfp import dsl


@dsl.component(
    base_image="python:3.9",
    packages_to_install=["pandas", "scikit-learn"]
)
def load_data(dataset_path: str) -> str:
    """Load and preprocess training data."""
    import json

    # Simulate data loading
    data_info = {
        "rows": 1000,
        "features": 10,
        "dataset_path": dataset_path
    }

    return json.dumps(data_info)


@dsl.component(
    base_image="python:3.9",
    packages_to_install=["scikit-learn"]
)
def train_model(data_info: str, model_type: str) -> str:
    """Train ML model."""
    import json

    data = json.loads(data_info)

    # Simulate model training
    model_info = {
        "model_type": model_type,
        "accuracy": 0.95,
        "trained_on_rows": data["rows"]
    }

    return json.dumps(model_info)


@dsl.component(
    base_image="python:3.9"
)
def evaluate_model(model_info: str) -> str:
    """Evaluate trained model."""
    import json

    model = json.loads(model_info)

    # Simulate model evaluation
    metrics = {
        "accuracy": model["accuracy"],
        "precision": 0.93,
        "recall": 0.94,
        "f1_score": 0.935
    }

    return json.dumps(metrics)


@dsl.pipeline(
    name="example-training-pipeline",
    description="Example ML training pipeline for demonstration"
)
def training_pipeline(
    dataset_path: str = "s3://my-bucket/dataset.csv",
    model_type: str = "random_forest"
):
    """
    Example training pipeline.

    Args:
        dataset_path: Path to training dataset
        model_type: Type of model to train (random_forest, svm, etc.)
    """
    # Load data
    load_data_task = load_data(dataset_path=dataset_path)

    # Train model
    train_model_task = train_model(
        data_info=load_data_task.output,
        model_type=model_type
    )

    # Evaluate model
    evaluate_model_task = evaluate_model(
        model_info=train_model_task.output
    )


if __name__ == "__main__":
    # For local testing
    from kfp import compiler

    compiler.Compiler().compile(
        pipeline_func=training_pipeline,
        package_path="example_training_pipeline.yaml"
    )
    print("Pipeline compiled successfully!")
