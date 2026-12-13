"""Choose the foundation model's backend: the offline stand-in, or the pinned Chronos-2."""


def foundation_model(backend: str = "standin"):
    if backend == "chronos":
        from .tsfm_chronos import Chronos2
        return Chronos2()
    from .standin import StandIn
    return StandIn()
