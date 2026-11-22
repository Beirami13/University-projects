import csv
import os
import tempfile
import unittest

from lexer import Lexer, TableError

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")


class LexerTests(unittest.TestCase):
    def setUp(self):
        self.lexer = Lexer.from_dir(DATA)

    def token_types(self, text):
        result = self.lexer.scan(text)
        self.assertEqual(result.errors, [])
        return [(token.type, token.lexeme) for token in result.tokens]

    def test_integer_numbers(self):
        self.assertEqual(self.token_types("0 17 2048"), [
            ("INT_LIT", "0"), ("INT_LIT", "17"), ("INT_LIT", "2048")
        ])

    def test_identifiers(self):
        self.assertEqual(self.token_types("x _temp item2"), [
            ("ID", "x"), ("ID", "_temp"), ("ID", "item2")
        ])

    def test_keywords_and_longest_match(self):
        self.assertEqual(self.token_types("if int iff int1 in If"), [
            ("KW_IF", "if"), ("KW_INT", "int"), ("ID", "iff"),
            ("ID", "int1"), ("ID", "in"), ("ID", "If")
        ])

    def test_operators_and_parentheses(self):
        self.assertEqual(self.token_types("(x+12)*y"), [
            ("LPAREN", "("), ("ID", "x"), ("PLUS", "+"),
            ("INT_LIT", "12"), ("RPAREN", ")"), ("MUL", "*"), ("ID", "y")
        ])

    def test_whitespace_and_positions(self):
        result = self.lexer.scan("x +\n  int")
        self.assertEqual([(t.type, t.line, t.col) for t in result.tokens], [
            ("ID", 1, 1), ("PLUS", 1, 3), ("KW_INT", 2, 3)
        ])

    def test_illegal_characters_and_recovery(self):
        result = self.lexer.scan("x @ + # 5")
        self.assertEqual([t.type for t in result.tokens], ["ID", "PLUS", "INT_LIT"])
        self.assertEqual([e.kind for e in result.errors], ["ILLEGAL_CHAR", "ILLEGAL_CHAR"])
        self.assertEqual([(e.line, e.col) for e in result.errors], [(1, 3), (1, 7)])

    def test_csv_drives_scanner_behavior(self):
        with tempfile.TemporaryDirectory() as folder:
            for name in ("dfa_table.csv", "char_classes.csv", "tokens.csv"):
                with open(os.path.join(DATA, name), encoding="utf-8") as source:
                    content = source.read()
                with open(os.path.join(folder, name), "w", encoding="utf-8", newline="") as target:
                    target.write(content)
            path = os.path.join(folder, "dfa_table.csv")
            with open(path, encoding="utf-8", newline="") as source:
                rows = list(csv.reader(source))
            plus_column = rows[0].index("c7")
            rows[1][plus_column] = "-1"
            with open(path, "w", encoding="utf-8", newline="") as target:
                csv.writer(target).writerows(rows)
            altered = Lexer(path, os.path.join(folder, "char_classes.csv"),
                            os.path.join(folder, "tokens.csv"))
            result = altered.scan("+")
            self.assertEqual(result.tokens, [])
            self.assertEqual([error.kind for error in result.errors], ["ILLEGAL_CHAR"])

    def test_assignment_operator(self):
        self.assertEqual(self.token_types("x = 5"), [
            ("ID", "x"), ("ASSIGN", "="), ("INT_LIT", "5")
        ])

    def test_single_line_and_block_comments(self):
        self.assertEqual(self.token_types("x // comment\n = 5"), [
            ("ID", "x"), ("ASSIGN", "="), ("INT_LIT", "5")
        ])
        self.assertEqual(self.token_types("x /* multi \n line */ = 5"), [
            ("ID", "x"), ("ASSIGN", "="), ("INT_LIT", "5")
        ])

    def test_unterminated_block_comment(self):
        result = self.lexer.scan("x = 5 /* comment")
        self.assertEqual([(t.type, t.lexeme) for t in result.tokens], [
            ("ID", "x"), ("ASSIGN", "="), ("INT_LIT", "5")
        ])
        self.assertEqual([e.kind for e in result.errors], ["UNTERMINATED_COMMENT"])

    def test_invalid_table_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "bad.csv")
            with open(path, "w", encoding="utf-8") as target:
                target.write("wrong,header\n1,2\n")
            with self.assertRaises(TableError):
                Lexer(path, os.path.join(DATA, "char_classes.csv"),
                      os.path.join(DATA, "tokens.csv"))


if __name__ == "__main__":
    unittest.main()
