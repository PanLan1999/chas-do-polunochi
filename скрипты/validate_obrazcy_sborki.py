"""Проверяет связи генераторов с существующими примерами, решениями и проверками."""
from obrazcy_sborki import ROOT, profiles, decisions


def main():
    assigned = set()
    entries = profiles()
    for entry in entries:
        for source in [entry['образец'], *entry.get('другие образцы', [])]:
            assert (ROOT/source).is_file(), source
        assert entry['результат'].strip(), entry['раздел']
        decisions(entry)
        for path in entry['генераторы'] + entry['проверки']:
            assert (ROOT/path).is_file(), path
        for path in entry['генераторы']:
            assert path not in assigned, path
            assigned.add(path)
    renderers = {p.relative_to(ROOT).as_posix() for p in (ROOT/'скрипты').glob('render_*.py')}
    assert renderers <= assigned, sorted(renderers - assigned)
    print(f'{len(assigned)} генераторов, {len(entries)} разделов. Ссылки на образцы и решения проверены.')


if __name__ == '__main__':
    main()
