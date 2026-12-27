"""Pawn promotion.

A pawn reaching its last rank must become a queen, rook, bishop or knight.
The player chooses which one in a popup; the turn is not finished and mate is
not declared until that choice has been made.
"""
from pathlib import Path
from types import SimpleNamespace

import pygame
import pytest

import game
from Bishop import Bishop
from infra import ChessBoard, Square
from King import King
from Knight import Knight
from Pawn import Pawn
from promotion import PROMOTION_CHOICES, isPromotionMove, pieceImagePath, promotePawn
from Queen import Queen
from Rook import Rook

SRC = Path(__file__).resolve().parent.parent / "src"
CHOICE_IDS = [pieceType.__name__.lower() for pieceType in PROMOTION_CHOICES]


def put(board, pieceType, x, y, isWhite):
    square = board.squares[x][y]
    piece = pieceType(x=x, y=y, path=pieceImagePath(pieceType, isWhite), square=square, isWhite=isWhite)
    square.piece, square.isOccupied = piece, True
    return piece


def emptyBoard():
    return ChessBoard([[Square((x + y) % 2 == 0, x=x, y=y) for y in range(8)] for x in range(8)])


def moveToLastRank(board, pawn, row):
    pawn.square.piece, pawn.square.isOccupied = None, False
    square = board.squares[row][pawn.y]
    square.piece, square.isOccupied = pawn, True
    pawn.square, pawn.x = square, row


# ---------- pure promotion rules ----------

@pytest.mark.parametrize("isWhite, lastRow", [(True, 0), (False, 7)], ids=["white", "black"])
def test_only_the_last_rank_triggers_promotion(board, place, isWhite, lastRow):
    pawn = place(Pawn, 6 if isWhite else 1, 3, isWhite)
    for row in range(8):
        assert isPromotionMove(pawn, row) is (row == lastRow)


@pytest.mark.parametrize("pieceType", [Queen, Rook, Bishop, Knight, King], ids=["queen", "rook", "bishop", "knight", "king"])
@pytest.mark.parametrize("row", [0, 7])
def test_only_pawns_can_promote(board, place, pieceType, row):
    piece = place(pieceType, 1, 0, True)
    assert not isPromotionMove(piece, row)


@pytest.mark.parametrize("pieceType", PROMOTION_CHOICES, ids=CHOICE_IDS)
@pytest.mark.parametrize("isWhite", [True, False], ids=["white", "black"])
def test_promotion_replaces_pawn_with_chosen_piece(board, place, pieceType, isWhite):
    pawn = place(Pawn, 6 if isWhite else 1, 3, isWhite)
    lastRow = 0 if isWhite else 7
    moveToLastRank(board, pawn, lastRow)
    square = pawn.square

    promoted = promotePawn(pawn, pieceType)

    assert type(promoted) is pieceType
    assert promoted.isWhite is isWhite
    assert (promoted.x, promoted.y) == (lastRow, 3)
    assert promoted.square is square
    assert square.piece is promoted and square.isOccupied
    assert promoted.image_path == pieceImagePath(pieceType, isWhite)
    assert promoted.hasMoved
    assert promoted.image is None


@pytest.mark.parametrize("pieceType", [Pawn, King], ids=["pawn", "king"])
def test_invalid_promotion_target_is_rejected_without_changing_board(board, place, pieceType):
    pawn = place(Pawn, 1, 4, True)
    moveToLastRank(board, pawn, 0)
    square = pawn.square

    with pytest.raises(ValueError, match="queen, rook, bishop or knight"):
        promotePawn(pawn, pieceType)

    assert square.piece is pawn and square.isOccupied
    assert pawn.square is square


def test_pawn_cannot_promote_before_reaching_last_rank(board, place):
    pawn = place(Pawn, 3, 4, True)

    with pytest.raises(ValueError, match="last rank"):
        promotePawn(pawn, Queen)

    assert pawn.square.piece is pawn and pawn.square.isOccupied


def test_non_pawn_cannot_be_promoted(board, place):
    rook = place(Rook, 0, 0, True)

    with pytest.raises(ValueError, match="Only a pawn"):
        promotePawn(rook, Queen)

    assert rook.square.piece is rook and rook.square.isOccupied


# ---------- playing it in the real game loop ----------

def click(row, col):
    return col * game.SQUARE_SIZE + 50, row * game.SQUARE_SIZE + 50


def runGame(monkeypatch, board, clicks):
    """Run game.main() with the given board and pixel clicks; return drawn boards and banners."""
    monkeypatch.chdir(SRC)
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    positions = iter(clicks)
    script = [[SimpleNamespace(type=pygame.MOUSEBUTTONDOWN)] for _ in clicks] + [[SimpleNamespace(type=pygame.QUIT)]]
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: next(positions))
    monkeypatch.setattr(pygame.event, "get", lambda: script.pop(0))
    monkeypatch.setattr(game, "initializeBoard", lambda: board.squares)
    monkeypatch.setattr(game, "initializePieces", lambda _board: None)
    boards, messages = [], []
    original = game.printBoard

    def capture(screen, drawnBoard, *args):
        boards.append(drawnBoard)
        messages.append(args[1] if len(args) > 1 else None)
        original(screen, drawnBoard, *args)

    monkeypatch.setattr(game, "printBoard", capture)
    game.main()
    return boards, messages


def promotionBoard(extraPawns=False):
    """Kings on e1/e8, a white pawn on b7 ready to promote on b8, and optionally black pawns on d7/e7/f7."""
    board = emptyBoard()
    put(board, King, 7, 4, True)
    put(board, King, 0, 4, False)
    put(board, Pawn, 1, 1, True)
    if extraPawns:
        for col in (3, 4, 5):
            put(board, Pawn, 1, col, False)
    return board


def test_pawn_waits_on_last_rank_instead_of_auto_promoting(monkeypatch):
    board = promotionBoard()
    boards, _ = runGame(monkeypatch, board, [click(1, 1), click(0, 1)])

    piece = boards[-1].squares[0][1].piece
    assert type(piece) is Pawn and piece.isWhite
    assert piece.square is board.squares[0][1]
    assert board.squares[1][1].piece is None and not board.squares[1][1].isOccupied


@pytest.mark.parametrize("pieceType", PROMOTION_CHOICES, ids=CHOICE_IDS)
def test_player_chooses_promotion_piece_by_clicking_popup(monkeypatch, pieceType):
    board = promotionBoard()
    choice = game.promotionChoiceRects()[pieceType].center
    boards, messages = runGame(monkeypatch, board, [click(1, 1), click(0, 1), choice])

    piece = boards[-1].squares[0][1].piece
    assert type(piece) is pieceType
    assert piece.isWhite and (piece.x, piece.y) == (0, 1)
    assert piece.square is board.squares[0][1]
    assert piece.image is not None
    assert piece.image_path == pieceImagePath(pieceType, True)
    assert boards[-1].lastPieceMoved is piece
    assert board.squares[1][1].piece is None and not board.squares[1][1].isOccupied
    assert messages[-1] is None


def test_pending_promotion_blocks_clicks_outside_popup(monkeypatch):
    board = promotionBoard()
    choice = game.promotionChoiceRects()[Knight].center
    # Click outside the panel, then try to select and move the black king before choosing.
    boards, _ = runGame(monkeypatch, board, [click(1, 1), click(0, 1), (0, 0), click(0, 4), click(1, 4), choice])

    assert type(boards[-1].squares[0][1].piece) is Knight
    assert isinstance(board.squares[0][4].piece, King)
    assert board.squares[1][4].piece is None


@pytest.mark.parametrize("pieceType, checkmate", [(Queen, True), (Rook, True), (Bishop, False), (Knight, False)], ids=CHOICE_IDS)
def test_checkmate_is_decided_by_the_chosen_promotion_piece(monkeypatch, pieceType, checkmate):
    # Promotion on b8 checks the black king on e8 along the back rank. Q and R give mate
    # (the pawns on d7/e7/f7 block every escape); B and N do not even give check.
    board = promotionBoard(extraPawns=True)
    choice = game.promotionChoiceRects()[pieceType].center
    boards, messages = runGame(monkeypatch, board, [click(1, 1), click(0, 1), choice])

    assert type(boards[-1].squares[0][1].piece) is pieceType
    assert messages[-1] == ("CHECKMATE" if checkmate else None)
