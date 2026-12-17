"""Équivalent API en dollars, calculé à partir des tokens bruts."""

KINDS = ("input", "output", "cache_read", "cache_write_5m", "cache_write_1h")


def _price(model, prices):
    matches = [name for name in prices if model == name or model.startswith(name + "-")]
    return prices[max(matches, key=len)] if matches else None


def cost(usage, prices):
    """None si un modèle n'a pas de tarif. La réflexion est déjà comprise dans la sortie."""
    total = 0.0
    for entry in usage:
        price = _price(entry["model"], prices)
        if price is None:
            return None
        share = entry.get("long_share", 0) if "long" in price else 0
        for kind in KINDS:
            rate = price.get(kind, 0)
            if share:
                rate = (1 - share) * rate + share * price["long"].get(kind, 0)
            total += entry.get(kind, 0) * rate / 1_000_000
    return total
