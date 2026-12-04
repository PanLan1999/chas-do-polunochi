"""Примеры из Basic Set Equipment, Ultra-Tech Cybernetics и импортированных листов."""
from pathlib import Path
from lxml import etree as ET, html
from gmentor_equipment import damage_text
from render_mosol_gear import sync
import render_gmentor_gear as gear


def bonuses(item):
    return [(b.findtext('location'), int(b.findtext('amount')), tuple(b.findall('damage-type')))
            for b in item.findall('dr_bonus')]


def driving_defaults(transport):
    return [tuple(rule.findtext(tag,'') for tag in ('type','name','specialization','modifier'))
            for rule in transport.findall('default')]


def library_mechanics(root):
    folder = root / 'каталог/gmentor'
    implants = ET.parse(folder / 'biblioteka-implanty.xml')
    weapons = ET.parse(folder / 'biblioteka-oruzhie.xml')
    for doc in (implants, weapons):
        assert doc.getroot().tag == 'template' and doc.getroot().get('lib') == 'yes'
        for mode in doc.xpath('//melee_weapon | //ranged_weapon'):
            assert mode.findtext('damage') and mode.find('default') is not None
            for rule in mode.xpath('default[type="Skill"]'):
                assert rule.findtext('name') and '(' not in rule.findtext('name')

    cards = {e.findtext('description'): e for e in weapons.iter('equipment')}
    for row in gear.load('weapons')['weapons']:
        mode = cards[row['name']].find('ranged_weapon')
        if 'M' in str(row.get('st', '')):
            assert mode.xpath('default[name="Gunner" and modifier="0"]')
        else:
            assert mode.xpath('default[name="Gun!" and not(specialization) and modifier="0"]')
    for row in gear.load('attachments')['attachments'].values():
        card = cards[row['name']]
        if row.get('skill_bonus'):
            assert int(card.findtext('equipment_modifier/skill_level')) == row['skill_bonus']
            assert card.find('skill_bonus') is None
    for key, row in gear.load('ammo')['ammo'].items():
        card = cards[row.get('name', key)]
        if row.get('is_standard'):
            assert card.find('equipment_modifier') is None
        if not row.get('is_weapon_variant'):
            assert not card.xpath('equipment_modifier/value | equipment_modifier/weight')
    assert cards['Монострунный выкидной'].xpath('melee_weapon[usage and default[name="Whip" and modifier="-3"]]')
    assert cards['Экспансивный'].findtext('notes').find('ступень выше') >= 0

    passive = implants.xpath('//advantage[name="Enhanced Time Sense"]')[0]
    assert {b.findtext('attribute') for b in passive.findall('attribute_bonus')} == {'dodge','parry','block','fright check'}
    assert passive.findtext('skill_bonus/name') == 'fast-draw'
    for adv in implants.xpath('//advantage[name="Lifting ST"]/attribute_bonus'):
        assert adv.find('attribute').get('limitation') == 'lifting only'
    assert implants.xpath('//advantage[name="Lifting ST"]/attribute_bonus')
    assert not implants.xpath('//advantage[name="High Manual Dexterity"]/skill_bonus')
    assert implants.xpath('//advantage[name="Nictitating Membrane"]/dr_bonus[location="eyes"]')
    assert implants.xpath('//advantage[name="Nictitating Membrane"]/dr_bonus[contains(location,"@Какой глаз?@")]')
    assert implants.xpath('//advantage[name="Extra Arm"]/melee_weapon[default[name="Monowire Whip"]]')
    assert implants.xpath('//advantage/ranged_weapon[damage="1d(5) cut"][default[specialization="Projectile"]]')


def main():
    root = Path(__file__).resolve().parents[1]
    library_mechanics(root)
    armor = {(row['name_en'], str(row['tl'])): row for row in gear.load('armor')['armor']}
    for name, tl, high, low in [('Nanoweave Jacket','10',18,6),('Reflex Jacket','9',12,4)]:
        card = ET.fromstring(gear.render_armor(armor[name,tl]).encode())
        for loc in ('arms','torso'):
            rows = [b for b in bonuses(card) if b[0] == loc]
            for kind, value in [('pi',high), ('cut',high), ('burn',low), ('cr',low)]:
                assert sum(v for _,v,types in rows if not types or any(t.text == kind for t in types)) == value
    assert damage_text('3d (3) pi-') == '3d(3) pi-'
    assert damage_text('(2d+1)×3 cr') == '2d+1x3 cr'
    assert damage_text('1d cr [1d]') == '1d cr [1d]'
    combined = html.fragment_fromstring((root/'каталог/gmentor/chas-do-polunochi.xml').read_text(encoding='utf-8'),create_parent='root')
    assert combined.xpath('.//equipment[ranged_weapon]')
    assert not combined.xpath('.//equipment[not(description) or not(quantity)] | .//equipment/dr_bonus/amount/v | .//ranged_weapon[not(default)]')
    assert combined.xpath('.//advantage_container[@type="meta trait"][advantage]')
    samples = ET.parse(root/'справка/gmentor/obrazcy/mentor-transport-konechnosti.xml')
    rules = driving_defaults(samples.find('transport'))
    assert len(rules) == 4
    expected = samples.xpath('./implant[@source="Рука (одна) бионическая"]/dr_bonus/location/text()')
    actual = combined.xpath('.//advantage_container[name="Бионическая рука"]/advantage[name="Damage Resistance"]/dr_bonus/location/text()')
    assert set(expected) == set(actual)
    folder = root/'Ментор Гурпса'
    if folder.is_dir():
        for filename, bike in [('Автотранспорт из*','Brennan Apollo'),('Автотранспорт,*','HAWON Bubble')]:
            source = next(folder.rglob(filename + '.xml'))
            library = html.fragment_fromstring(source.read_text(encoding='utf-8-sig'),create_parent='root')
            vehicle = library.xpath('.//equipment[description=$bike]/transport', bike=bike)[0]
            assert driving_defaults(vehicle) == rules, source.name
    for path in sorted((root/'персонажи').glob('mosol*.gmentor.xml')):
        raw = path.read_text(encoding='utf-8')
        assert sync(raw,armor) == raw, path.name
        sheet = ET.fromstring(raw.encode())
        assert not sheet.xpath('.//equipment/dr_bonus/amount/v | .//transport[not(default)]')
        for mode in sheet.xpath('.//equipment/ranged_weapon'):
            assert mode.find('default') is not None and mode.findtext('damage'), path.name
        for bike in sheet.xpath('.//transport[default[specialization="Motorcycle"]]'):
            assert set(rules) <= set(driving_defaults(bike)), path.name
        if path.name == 'mosol-bayker-podryvnik.gmentor.xml':
            assert len(sheet.xpath('.//equipment')) == 28
            assert len(sheet.xpath('./advantage_list//advantage_container[@type="meta trait"]')) == 4
            pocket = sheet.xpath('.//equipment_container[description="Тайник в левом предплечье"]')[0]
            load = sum(float(e.findtext('weight')) * int(e.findtext('quantity')) for e in pocket.findall('equipment'))
            assert abs(load - 2.05) < 1e-6 and all(e.get('state')=='not carried' for e in pocket.findall('equipment'))
            assert sheet.xpath('.//advantage[name="Payload (2.9 lb)"]')
    print('Проверены раздельная DR, формулы кубиков, рабочие поля сводной библиотеки и четыре листа Мосола.')


if __name__ == '__main__':
    main()
