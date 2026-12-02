"""Petit lot de couvertures, avec cache local en option."""

import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.loader import Resources
from services.covers import Covers
from services.search import Search


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", type=int, nargs="*", help="Identifiants Goodbooks-10k")
    parser.add_argument("--search", default="", help="Titre, auteur ou ISBN")
    parser.add_argument("--limit", type=int, default=20, choices=range(1, 101), metavar="1..100")
    parser.add_argument("--open-library", action="store_true", help="Activer les alternatives ISBN à débit limité")
    parser.add_argument("--cache-images", action="store_true", help="Préparer une démo hors ligne")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    resources = Resources()
    covers = Covers(resources.catalog)
    ids = args.ids or Search(resources.catalog).find(args.search)[:args.limit]
    covers.verify(ids, limit=args.limit, alternatives=args.open_library,
                  cache_images=args.cache_images, force=args.force)
    visible = sum(covers.get(book) is not None for book in ids)
    print(f"{visible}/{len(ids)} couvertures vérifiées. Registre local : {covers.cache_file}")


if __name__ == "__main__":
    main()
