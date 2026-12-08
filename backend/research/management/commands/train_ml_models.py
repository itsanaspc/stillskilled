from research.experiments.cli import OperatorCommand


class Command(OperatorCommand):
    help = "Train one verified experimental protocol when authorized data is ready."
    operation = "train"
