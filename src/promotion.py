"""Pawn promotion rules, independent of pygame so they can be tested offline."""
from __future__ import annotations

from typing import TYPE_CHECKING

from Bishop import Bishop
from Knight import Knight
from Pawn import Pawn
from Queen import Queen
from Rook import Rook

if TYPE_CHECKING:
    from Piece import Piece

# A pawn may become any of these four pieces, never a pawn or a king.
PROMOTION_CHOICES: tuple[type[Piece], ...] = (Queen, Rook, Bishop, Knight)


def isPromotionMove(piece: Piece, row: int) -> bool:
    """True if `piece`, having just moved to `row`, must be promoted."""
    return isinstance(piece, Pawn) and row == (0 if piece.isWhite else 7)


def pieceImagePath(pieceType: type[Piece], isWhite: bool) -> str:
    colour = "white" if isWhite else "black"
    return f"../img/{colour}/{pieceType.__name__.lower()}.png"


def promotePawn(pawn: Pawn, pieceType: type[Piece]) -> Piece:
    """Replace `pawn` on its last-rank square with `pieceType` and return the new piece."""
    if not isinstance(pawn, Pawn):
        raise ValueError("Only a pawn can be promoted")
    if pieceType not in PROMOTION_CHOICES:
        raise ValueError("A pawn can only become a queen, rook, bishop or knight")
    if not isPromotionMove(pawn, pawn.x):
        raise ValueError("A pawn can only be promoted on its last rank")

    square = pawn.square
    promoted = pieceType(
        x=pawn.x,
        y=pawn.y,
        path=pieceImagePath(pieceType, pawn.isWhite),
        square=square,
        isWhite=pawn.isWhite,
    )
    promoted.hasMoved = True
    square.piece = promoted
    square.isOccupied = True
    return promoted
