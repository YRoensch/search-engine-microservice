from __future__ import annotations

from service import Product


def build_catalog(size: int = 5000) -> list[Product]:
    categories = ["audio", "compute", "displays", "peripherals", "storage"]
    prefixes = ["Pro", "Ultra", "Lite", "Studio", "Air", "Core"]
    nouns = ["Keyboard", "Monitor", "Dock", "Drive", "Headset", "Mouse", "Hub", "Webcam"]

    items: list[Product] = []
    for i in range(size):
        cat = categories[i % len(categories)]
        prefix = prefixes[(i * 3) % len(prefixes)]
        noun = nouns[(i * 7) % len(nouns)]
        price = round(19.0 + ((i * 37) % 4800) / 10.0, 2)
        rating = round(3.0 + ((i * 13) % 21) / 10.0, 1)
        items.append(
            Product(
                id=f"sku-{i:05d}",
                name=f"{prefix} {noun} {i}",
                category=cat,
                price=price,
                rating=rating,
            )
        )
    return items