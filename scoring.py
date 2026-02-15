"""Innovation Index calculation and high-score flagging."""


def calculate_innovation_index(
    scientific_novelty: float,
    feasibility: float,
    commercial_potential: float,
) -> float:
    """Calculate Innovation Index: (Novelty × 0.4) + (Feasibility × 0.3) + (Commercial × 0.3)"""
    return round(
        scientific_novelty * 0.4 + feasibility * 0.3 + commercial_potential * 0.3, 2
    )


def is_high_scoring(innovation_index: float, threshold: float = 7.5) -> bool:
    """Check if an entry qualifies for project incubation."""
    return innovation_index > threshold


def should_auto_link(novelty_score: float, threshold: float = 7.0) -> bool:
    """Check if novelty score qualifies for automatic project linking."""
    return novelty_score >= threshold
