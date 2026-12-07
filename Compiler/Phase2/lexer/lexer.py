
import ply.lex as lex
from .tokens import tokens, reserved


def find_column(text, pos):
    last_newline = text.rfind('\n', 0, pos)

    if last_newline < 0:
        return pos + 1

    return pos - last_newline


def add_error(t, message, character=None):
    t.lexer.errors.append({
        'line': t.lineno,
        'column': find_column(t.lexer.lexdata, t.lexpos),
        'character': t.value if character is None else character,
        'message': message,
    })


def t_STRING_LIT(t):
    r'"([^"\\\n]|\\.)*"'
    return t


def t_UNTERMINATED_STRING(t):
    r'"([^"\\\n]|\\.)*(?=\n|$)'
    add_error(t, 'Unterminated string literal')


def t_CHAR_LIT(t):
    r"'([^'\\\n]|\\.)'"
    return t


def t_INVALID_CHAR_LIT(t):
    r"'([^'\\\n]|\\.)*'"
    add_error(t, 'Invalid character literal')


def t_UNTERMINATED_CHAR(t):
    r"'([^'\\\n]|\\.)*(?=\n|$)"
    add_error(t, 'Unterminated character literal')


def t_BLOCK_COMMENT(t):
    r'/\*[\s\S]*?\*/'
    t.lexer.lineno += t.value.count('\n')


def t_UNTERMINATED_COMMENT(t):
    r'/\*[\s\S]*'
    add_error(t, 'Comment not closed', '/*')
    t.lexer.lineno += t.value.count('\n')


def t_LINE_COMMENT(t):
    r'//[^\n]*'


def t_UNEXPECTED_COMMENT_END(t):
    r'\*/'
    add_error(t, 'Unexpected comment closing')


def t_INVALID_HEX(t):
    r'0[xX](?:[0-9a-fA-F]*[G-Zg-z_][A-Za-z0-9_]*|[0-9a-fA-F]+)'
    add_error(t, 'Invalid hexadecimal number')


def t_INVALID_NUMBER(t):
    r'''(?:
        [0-9]+\.[0-9]*[A-Za-z_][A-Za-z0-9_]*
        |
        [0-9]+[A-Za-z_][A-Za-z0-9_]*
        |
        [0-9]+\.[0-9]*\.[0-9A-Za-z_.]*
        |
        \.\.[0-9A-Za-z_.]*
        |
        \.[0-9][0-9A-Za-z_.]*
        |
        [0-9]+[eE][+-]?[A-Za-z0-9_]*
    )'''
    add_error(t, 'Invalid numeric literal')


def t_INVALID_SEQUENCE(t):
    r"""[^A-Za-z0-9_\s+\-*/%=!<>&|(){}\[\],;'"][A-Za-z0-9_@#$\.]*"""
    add_error(t, 'Invalid token')


def t_FLOAT_LIT(t):
    r'[0-9]+\.[0-9]+([eE][+-]?[0-9]+)?'
    return t


def t_INT_LIT(t):
    r'0[xX][0-9a-fA-F]+|[0-9]+'
    return t


def t_ID(t):
    r'[A-Za-z_][A-Za-z0-9_]*'
    t.type = reserved.get(t.value, 'ID')
    return t


t_EQ = r'=='
t_NE = r'!='
t_LE = r'<='
t_GE = r'>='

t_AND = r'&&'
t_OR = r'\|\|'

t_PLUS = r'\+'
t_MINUS = r'-'
t_TIMES = r'\*'
t_DIVIDE = r'/'
t_MOD = r'%'

t_ASSIGN = r'='

t_LT = r'<'
t_GT = r'>'
t_NOT = r'!'

t_LPAREN = r'\('
t_RPAREN = r'\)'

t_LBRACE = r'\{'
t_RBRACE = r'\}'

t_LBRACKET = r'\['
t_RBRACKET = r'\]'

t_COMMA = r','
t_SEMI = r';'


def t_newline(t):
    r'\n+'
    t.lexer.lineno += len(t.value)


t_ignore = ' \t\r'


def t_error(t):
    add_error(t, 'Bad character', t.value[0])
    t.lexer.skip(1)


lexer = lex.lex()


def scan(text):
    lexer.errors = []
    lexer.lineno = 1
    lexer.input(text)

    result = []

    for tok in iter(lexer.token, None):
        result.append({
            'type': tok.type,
            'lexeme': tok.value,
            'line': tok.lineno,
            'column': find_column(text, tok.lexpos),
        })

    return result, list(lexer.errors)
