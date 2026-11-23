"""Показывает образцы генератора. --run запускает его с обычными аргументами."""
import argparse
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import yaml


ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / 'справка/obrazcy-sborki.yaml'


def profiles():
    return yaml.safe_load(INDEX.read_text(encoding='utf-8'))


def decisions(profile):
    return [next((ROOT / 'решения').glob(number + '-*.md')) for number in profile['решения']]


def verify(entry):
    example = ROOT / entry['образец']
    if example.suffix == '.docx':
        with ZipFile(example) as document:
            assert document.testzip() is None, example
            xml = ElementTree.fromstring(document.read('word/document.xml'))
            assert xml.find('.//{*}body/{*}p') is not None, example
    for check in entry['проверки']:
        args = entry.get('параметры проверок', {}).get(check, [])
        subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / check), *args],
                       cwd=ROOT / entry.get('каталог запуска', '.'),
                       stdout=sys.stderr, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true', help='запустить выбранный Python-генератор')
    parser.add_argument('--check', action='store_true', help='выполнить проверки выбранного раздела')
    parser.add_argument('generator', nargs='?', help='имя генератора или путь относительно проекта')
    parser.add_argument('args', nargs=argparse.REMAINDER)
    options = parser.parse_args()
    entries = profiles()
    if not options.generator:
        for entry in entries:
            print(entry['раздел'], '—', ', '.join(Path(p).stem for p in entry['генераторы']))
        return
    matches = [(entry, Path(p)) for entry in entries for p in entry['генераторы']
               if options.generator.replace('\\','/') in (p, Path(p).stem, Path(p).name)]
    if len(matches) != 1:
        parser.error('Выберите генератор из списка, доступного без аргументов.')
    entry, path = matches[0]
    info = sys.stderr if options.run else sys.stdout
    print(entry['раздел'], entry['результат'], sep='\n', file=info)
    print('Образец', ROOT / entry['образец'], file=info)
    for source in entry.get('другие образцы', []):
        print('Образец', ROOT / source, file=info)
    for decision in decisions(entry):
        print(decision.relative_to(ROOT), file=info)
    for check in entry['проверки']:
        print('Проверка', check, file=info)
    if options.run:
        if path.suffix != '.py':
            parser.error('У этого генератора браузерная точка входа.')
        sys.stdout.flush()
        args = options.args[1:] if options.args[:1] == ['--'] else options.args
        subprocess.run([sys.executable, '-X', 'utf8', str(ROOT / path), *args],
                       cwd=ROOT / entry.get('каталог запуска', '.'), check=True)
    if options.check:
        verify(entry)


if __name__ == '__main__':
    main()
