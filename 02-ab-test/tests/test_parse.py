"""The parser, on a hand-written file. Names are invented."""
import io

from fetch import count_plies, parse

PGN = b"""[Event "Rated Blitz game"]
[White "Anna"]
[Black "Bora"]
[Result "1-0"]
[UTCDate "2019.11.01"]
[UTCTime "00:01:05"]
[WhiteElo "1500"]
[BlackElo "1510"]
[TimeControl "180+2"]
[Termination "Time forfeit"]

1. e4 { [%clk 0:03:00] } e5 { [%clk 0:03:00] } 2. Nf3 { [%clk 0:02:59] } 1-0

[Event "Rated Bullet tournament https://example.org/x"]
[White "bora"]
[Black "Cem"]
[WhiteTitle "BOT"]
[Result "1/2-1/2"]
[UTCDate "2019.11.01"]
[UTCTime "00:02:00"]
[WhiteElo "?"]
[BlackElo "1600"]
[TimeControl "60+0"]
[Termination "Normal"]

1. d4 d5 2. O-O-O 1/2-1/2

[Event "Rated Correspondence game"]
[White "Cem"]
[Black "Anna"]
[Result "*"]
[UTCDate "2019.11.02"]
[UTCTime "00:00:00"]
[WhiteElo "1600"]
[BlackElo "1500"]
[TimeControl "-"]
[Termination "Unterminated"]

*

"""


def test_fields_are_read_as_written():
    df = parse(io.BytesIO(PGN))
    assert df["started"].tolist() == [1572566465, 1572566520, 1572652800]
    assert df["white_half_points"].tolist() == [2, 1, -1]
    assert df["white_elo"].tolist() == [1500, -1, 1600]
    assert df["base"].tolist() == [180, 60, -1] and df["increment"].tolist() == [2, 0, -1]
    assert df["plies"].tolist() == [3, 3, 0]
    assert df["time_forfeit"].tolist() == [1, 0, 0]
    assert df["tournament"].tolist() == [0, 1, 0] and df["bot"].tolist() == [0, 1, 0]


def test_a_player_keeps_one_number_whatever_the_spelling():
    df = parse(io.BytesIO(PGN))
    assert df["white_id"].tolist() == [1, 2, 3] and df["black_id"].tolist() == [2, 3, 1]


def test_a_game_cut_off_by_the_end_of_the_slice_is_dropped():
    cut = PGN[: PGN.index(b" 1/2-1/2\n")]            # the download stops in the middle of the second game
    assert len(parse(io.BytesIO(cut))) == 1


def test_comments_and_variations_are_not_moves():
    assert count_plies(b"1. e4 { [%eval 0.2] } 1... e5 (1... c5) 2. Nf3?! 1-0\n") == 3
