"""Обновляет технические поля инвентаря Мосола из каталога. --check сверяет готовые листы."""
import argparse
from copy import deepcopy
from pathlib import Path
import re

from lxml import etree as ET
import render_gmentor_gear as gear
from gmentor_equipment import damage_text


def replace_field(parent, tag, text):
    node = parent.find(tag)
    if node is None:
        node = ET.SubElement(parent, tag)
    node.text = text


def inventory(section, armor, zones):
    for group in section.iter('equipment_container'):
        group.set('version', '3')
    defaults = ET.parse(gear.ROOT/'справка/gmentor/obrazcy/mentor-transport-konechnosti.xml').findall('transport/default')
    for vehicle in section.xpath('.//transport[default[name="Driving" and specialization="Motorcycle"]]'):
        def rule_key(node):
            return tuple(node.findtext(tag) or '' for tag in ('type','name','specialization','modifier'))
        present = {rule_key(node) for node in vehicle.findall('default')}
        for rule in defaults:
            if rule_key(rule) not in present:
                vehicle.append(deepcopy(rule))
    for item in section.iter('equipment'):
        key = item.findtext('description-loc'), item.findtext('tech_level')
        if key in armor:
            entry = armor[key]
            template = ET.fromstring(gear.render_armor(entry).encode())
            existing = item.findall('dr_bonus')
            position = item.index(existing[0]) if existing else len(item)
            for node in existing:
                item.remove(node)
            rows = template.findall('dr_bonus')
            # Односторонние зоны движок выводит отдельными строками без наследования arms/hands.
            for node in rows.copy():
                for loc in sorted(zones.get(node.findtext('location'), ())):
                    extra = deepcopy(node)
                    extra.find('location').text = loc
                    rows.append(extra)
            for i, node in enumerate(rows):
                item.insert(position + i, node)
            note = item.find('notes')
            if note is not None and 'DR против дробящего' in (note.text or ''):
                note.text = re.sub(r'DR против дробящего \d+', gear.armor_effects(entry)[1], note.text)
        elif item.findtext('description-loc') == 'Helmet, Motorcycle + Visor':
            for node in item.findall('dr_bonus/location'):
                if node.text == 'head':
                    node.text = 'skull'
        for amount in item.findall('dr_bonus/amount'):
            child = amount.find('v')
            if child is not None:
                amount.text = child.text
                amount.remove(child)
        if item.findtext('description') in ('Пороховая граната', 'Динамит 80 %, шашка 0,5 фунта'):
            for mode in item.findall('ranged_weapon'):
                if mode.find('default') is None:
                    for rule in (gear._default('Skill', 'Throwing'), gear._default('DX', modifier=-3)):
                        mode.append(ET.fromstring(''.join(rule).encode()))
        for mode in item.findall('ranged_weapon/damage'):
            if mode.text:
                mode.text = damage_text(mode.text)


def sync(raw, armor):
    root = ET.fromstring(raw.encode())
    zones = {}
    for loc in root.xpath('./advantage_list//dr_bonus/location/text()'):
        if loc in ('left arm', 'right arm', 'left hand', 'right hand'):
            zones.setdefault(loc.split()[1]+'s', set()).add(loc)
    section = root.find('equipment_list')
    if section is None or not len(section):
        return raw
    inventory(section, armor, zones)
    pocket = section.xpath('.//equipment_container[description="Тайник в левом предплечье"]')
    if pocket:
        # У этих двух листов обычная ST и нет Lifting ST. BL в Менторе округляется.
        lift = round(int(root.findtext('st')) ** 2 / 5)
        capacity = f'{lift / 10:g}'
        group = pocket[0]
        replace_field(group, 'notes', f'До {capacity.replace(".", ",")} фунта (UT211). Внутренний груз исключён из носимого веса (B74). При извлечении перевести предмет в «с собой».')
        for item in group.findall('equipment'):
            item.set('state', 'not carried')
        for item in section.xpath('./equipment_container[description="На себе"]'):
            replace_field(item, 'notes', f'Базовый подъём {lift} фунтов. Текущий вес показывает Ментор.')
        # Вне equipment_list меняются лишь параметры данной карточки и её пояснение.
        a = raw.index('<advantage_list>')
        b = raw.index('</advantage_list>', a)
        def pocket_capacity(match):
            ru = capacity.replace('.', ',')
            block = re.sub(r'(<name>Payload \()[^()]+(?=\)</name>)',
                           lambda m: m[1]+capacity+' lb', match[0])
            block = re.sub(r'(<name-loc>Багаж \()[^()]+(?=\)</name-loc>)',
                           lambda m: m[1]+ru+' фунта', block)
            return re.sub(r'У Мосола это [\d.,]+ фунта: общий ST \d+',
                          f"У Мосола это {ru} фунта: общий ST {root.findtext('st')}", block)

        traits = re.sub(r'<name>Тайник в левом предплечье</name>.*?(?=</advantage_container>)',
                        pocket_capacity,raw[a:b],flags=re.S)
        traits = re.sub(r'(<name>Бионическое вживленное оружие</name>)(?!\s*<reference>UT212</reference>)', r'\1<reference>UT212</reference>',traits)
        raw = raw[:a]+traits+raw[b:]
    body = ET.tostring(section, encoding='unicode',with_tail=False)
    body = re.sub(r'<([\w-]+)([^<>]*?)/>', lambda m: m[0] if m[1] in ('br','img','hr') else f'<{m[1]}{m[2]}></{m[1]}>',body)
    return re.sub(r'<equipment_list>.*?</equipment_list>', lambda _:body, raw, count=1, flags=re.S)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    armor = {(row['name_en'],str(row['tl'])):row for row in gear.load('armor')['armor']}
    for path in sorted((gear.ROOT/'персонажи').glob('mosol*.gmentor.xml')):
        raw = path.read_text(encoding='utf-8')
        result = sync(raw, armor)
        if result != raw:
            if args.check:
                raise SystemExit(f'{path.name}: требуется пересборка снаряжения')
            path.write_text(result, encoding='utf-8', newline='\n')
        print(path.name)


if __name__ == '__main__':
    main()
