import sys

from lexer.lexer import scan


def print_result(path, text):
    tokens, errors = scan(text)
    print(f"File {path}")
    for index, tok in enumerate(tokens, 1):
        print(f"{index:>4} {tok['type']:<16} {tok['lexeme']:<14} {tok['line']:>4} {tok['column']:>4}")
    for err in errors:
        print(f"Error line {err['line']} column {err['column']} "
              f"{err['message'].lower()} {err['character']}")
    print(f"Tokens {len(tokens)}")
    print(f"Errors {len(errors)}")


def main(argv):
    if argv:
        for path in argv:
            with open(path, encoding='utf-8') as handle:
                print_result(path, handle.read())
        return 0
    import gui
    gui.run()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
