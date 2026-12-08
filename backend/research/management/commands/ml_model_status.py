from research.experiments.cli import OperatorCommand


class Command(OperatorCommand):
    help = "Report live training readiness and experimental prediction availability."
    operation = "status"
