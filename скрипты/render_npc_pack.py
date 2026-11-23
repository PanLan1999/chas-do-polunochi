#!/usr/bin/env python3
"""Собирает семь НПС из YAML, используя штатные рендеры каталога.

python -X utf8 скрипты/render_npc_pack.py
Ни одна библиотека кампании при импорте рендеров не перезаписывается.
"""
from pathlib import Path
import sys, copy, math, re, json, hashlib
import yaml
from lxml import etree as ET

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / 'скрипты'
PACK = ROOT / 'персонажи' / 'npc-2026-11'
OUT = PACK / 'mentor'
sys.path.insert(0, str(SCRIPTS))

import render_gmentor_gear as G
import render_gmentor_lib as I
import render_gmentor_medicine as M
import render_gmentor_computers as C
import render_gmentor_software as S

def data(name):
    return yaml.safe_load((ROOT / 'данные' / (name + '.yaml')).read_text(encoding='utf-8'))

DATA = {n: data(n) for n in ('implants','weapons','armor','medicine','computers','software','attachments','ammunition','melee_weapons')}
def index_tree(obj, result=None):
    result = {} if result is None else result
    if isinstance(obj, dict):
        if 'id' in obj:
            result[obj['id']] = obj
        for v in obj.values(): index_tree(v, result)
    elif isinstance(obj, list):
        for v in obj: index_tree(v, result)
    return result
INDEX = {k: index_tree(v) for k,v in DATA.items()}
INDEX['attachments']={key:{**val,'id':key} for key,val in DATA['attachments']['attachments'].items()}

def parse_fragment(text):
    return ET.fromstring(('<root>' + text + '</root>').encode('utf-8'))

def library(filename, tag):
    from lxml import html
    source = ROOT / 'справка/gmentor/obrazcy' / filename
    tree = html.fragment_fromstring(source.read_text(encoding='utf-8-sig'), create_parent='root')
    return tree.findall('.//' + tag)

TRAITS = library('mentor-preimushchestva.xml','advantage')
SKILLS = library('mentor-umeniya.xml','skill')
QUIRKS = library('mentor-prichudy.xml','advantage')
SUPPLEMENT = library('mentor-dopolneniya.xml','advantage')

JACK = next(node for node in SUPPLEMENT if node.getparent().get('id')=='cable-jack')

def set_text(el, tag, value):
    child = el.find(tag)
    if child is None: child = ET.SubElement(el, tag)
    child.text = '' if value is None else str(value)
    return child

def find_lib(items, name, spec=None):
    matches = [e for e in items if e.findtext('name','').lower() == name.lower()]
    exact = [e for e in matches if e.findtext('specialization','') == (spec or '')]
    return (exact or matches or [None])[0]

def select_option(node, prefix):
    options = [m for m in node.findall('modifier') if m.findtext('name','').startswith(prefix)]
    if len(options) != 1:
        raise ValueError((node.findtext('name'), prefix))
    options[0].set('enabled','yes')

def trait(t):
    name = t['name']
    localized = t.get('name_ru',name)
    alias = {'Duty':'Duty (@Duty@)', 'Style Familiarity':'Style Familiarity(@Style@)',
             'Cross-Trained':'Cross-Trained(@Виды Оружия@)', 'Addiction':'Addiction (@Substance@)'}
    template = alias.get(name,name)
    if name == 'Code of Honor':
        template = "Code of Honor (Soldier's)" if t['points'] == -10 else 'Code of Honor (Stays Bought)'
    matches = [e for e in TRAITS + SUPPLEMENT if e.findtext('name') == template and e.getparent().get('id')!='cable-jack']
    if len(matches) != 1:
        raise ValueError(('Карточка преимущества',template,len(matches)))
    e = copy.deepcopy(matches[0])
    if name == 'Duty':
        set_text(e,'name',f'Duty ({localized})')
        select_option(e,'Почти всегда' if t['points'] == -20 else 'Весьма часто')
        if t['points'] == -20:
            select_option(e,'Особо опасная')
    elif name == 'Phantom Voices':
        select_option(e,'Тревожащие')
    elif name == 'Addiction':
        set_text(e, 'name', 'Addiction (Combat)')
        # Авторская адаптация B122 для состояния сцены. Вещество и его цена здесь не заданы.
        mod = ET.SubElement(e, 'modifier', version='1', enabled='yes')
        set_text(mod, 'name', 'Зависимость от боя')
        set_text(mod, 'cost', -10).set('type', 'points')
        set_text(mod, 'affects', 'total')
    elif name == 'Sense of Duty':
        select_option(e,'@Малая группа')
    elif name == 'Odious Personal Habit':
        select_option(e,'Реакция -1')
    elif name == 'Style Familiarity':
        set_text(e,'name','Style Familiarity(Assaulter)')
    elif name == 'Cross-Trained':
        set_text(e,'name','Cross-Trained(Rifle)')
    if t.get('levels'):
        set_text(e,'levels',t['levels'])
    if t.get('self_control'):
        set_text(e,'cr',t['self_control'])
    if t.get('notes'):
        set_text(e,'notes',t['notes'])
    set_text(e,'name-loc',localized)
    return e

def quirk(text):
    e = copy.deepcopy(next(t for t in QUIRKS if t.findtext('name')=='[quirk]'))
    set_text(e,'name-loc',text)
    return e

def skill_level(sk, ch):
    a={**ch['attributes'], **ch.get('secondary',{})}
    pts=sk['points']; assert pts>=1 and (pts in (1,2) or pts%4==0),sk
    step=0 if pts==1 else 1 if pts==2 else pts//4+1
    return a[sk['attr'].lower()]+{'E':0,'A':-1,'H':-2,'VH':-3}[sk['difficulty']]+step

def level_with_defaults(sk, ch, card, dx_penalty=0):
    # B173. Родственный изученный навык даёт эквивалент очков на шкале целевого.
    # Для исходного навыка берётся собственный уровень до бонусов и умолчаний.
    first_level = skill_level({**sk, 'points': 1}, ch)
    if sk['attr'] == 'dx':
        first_level += dx_penalty
    equivalent = 0
    for rule in card.findall('default'):
        if rule.findtext('type') != 'Skill':
            continue
        name, spec = rule.findtext('name'), rule.findtext('specialization')
        for other in ch['skills']:
            if other is sk or other['name'] != name or (spec and other.get('specialization') != spec):
                continue
            base = skill_level(other, ch) + (dx_penalty if other['attr'] == 'dx' else 0)
            delta = base + int(rule.findtext('modifier') or 0) - first_level
            credit = 0 if delta < 0 else 1 if delta == 0 else 2 if delta == 1 else 4 * (delta - 1)
            equivalent = max(equivalent, credit)
    points = sk['points'] + equivalent
    return first_level + (0 if points == 1 else 1 if points < 4 else 1 + points // 4)

def skill(sk,ch):
    name, spec = sk['name'], sk.get('specialization','')
    refs = [e for e in SKILLS if e.findtext('name')==name]
    exact = [e for e in refs if e.findtext('specialization','')==spec]
    matches = exact or [e for e in refs if '@' in e.findtext('specialization','')]
    if len(matches) != 1:
        raise ValueError(('Карточка умения',name,spec,len(matches)))
    e=copy.deepcopy(matches[0])
    if not exact:
        for field in e.iter('specialization'):
            if '@' in (field.text or ''): field.text=spec
        set_text(e,'name-loc',sk.get('name_ru',name))
    assert e.findtext('difficulty','').lower()==(sk['attr']+'/'+sk['difficulty']).lower(),sk
    set_text(e,'points',sk['points'])
    if e.find('tech_level') is not None: set_text(e,'tech_level',10)
    if sk.get('notes'): set_text(e,'notes',sk['notes'])
    return e

def num(v, default=0):
    if v is None:return default
    try:return float(str(v).split('/')[0])
    except (ValueError,TypeError):return default

def money(v):
    return '[НЕ НАЙДЕНО]' if v is None else f'${v:,.2f}'.replace(',',' ').replace('.00','')

def equipment(spec):
    source=spec['source']; item=INDEX[source][spec['id']]
    if source=='weapons': txt=G.render_weapon(item)
    elif source=='armor': txt=G.render_armor(item)
    elif source=='ammunition': txt=G.render_ammunition(item,20)
    elif source=='medicine': txt=M.render(item,DATA['medicine']['categories'][item['category']],DATA['medicine'],M.M.load()[1])
    elif source=='computers': txt=C.render(item,DATA['computers'],10)
    elif source=='software':
        meta=DATA['software']['meta']
        txt=S.render_item(item,meta['cost_table'],10,meta['razdely'][item['razdel']],complexity=spec.get('complexity'))
    elif source=='attachments':
        effect=G.attachment_effect(item)
        txt=G.equipment(description=item.get('name',item['id']),value=item.get('cost'),weight=item.get('weight'),tl=item.get('tl'),lc=item.get('lc'),notes=item.get('note',''),reference=str(item.get('source','')),blocks=[effect] if effect else [])
    elif source=='melee_weapons': txt=G.render_melee_weapon(item)
    else: raise ValueError(source)
    e=parse_fragment(txt).find('equipment'); assert e is not None
    e.set('state',spec.get('state','carried'))
    e.set('data-source',source);e.set('data-id',spec['id'])
    set_text(e,'quantity',spec.get('quantity',1))
    if source=='medicine' and item['category']=='immiki':
        desc=e.find('description-loc')
        desc.clear()
        desc.text='Препарат для персонажей с имплантами.'
        set_text(e,'notes',spec.get('notes','Запас препарата.'))
        set_text(e,'reference','Час до Полуночи, с. 91')
    if source=='attachments' and spec['id'].startswith('targeting_'):
        # Бонус конкретной винтовке добавляется её броску ниже. Бонус
        # к самому Guns/Rifle утёк бы через умолчание в чужой пистолет.
        for b in e.findall('skill_bonus'):e.remove(b)
    if spec.get('notes'):set_text(e,'notes',(e.findtext('notes','')+' '+spec['notes']).strip())
    # Разделяем физически отдельные переднюю/заднюю плиты: две плиты
    # покрывают один торс с разных направлений, а не складывают DR дважды.
    if spec.get('dr_override') is not None:
        for d in e.findall('dr_bonus/amount'):
            d.clear();d.text=str(spec['dr_override'])
    if spec.get('apply_bonuses') is False:
        for d in list(e):
            if d.tag.endswith('_bonus') or d.tag=='equipment_modifier':e.remove(d)
    return e

def custom_equipment(item):
    e=ET.Element('equipment',version='2',state=item.get('state','carried'))
    for k,v in {'description':item.get('name',item.get('description','Снаряжение')),'quantity':item.get('quantity',1),'value':item.get('cost',''),'weight':item.get('weight',''),'tech_level':item.get('tl',10),'reference':item.get('reference',''),'notes':item.get('notes','')}.items():set_text(e,k,v)
    return e

def points(ch):
    a=ch['attributes'];s=ch['secondary']
    primary=sum((a[k]-10)*v for k,v in {'st':10,'dx':20,'iq':20,'ht':10}.items())
    sec=(s['hp']-a['st'])*2+(s['fp']-a['ht'])*3+(s['will']-a['iq'])*5+(s['per']-a['iq'])*5+(s['basic_speed']-(a['dx']+a['ht'])/4)*20+(s['basic_move']-math.floor(s['basic_speed']))*5
    ad=sum(t['points'] for t in ch['advantages']);dis=sum(t['points'] for t in ch['disadvantages']);q=-len(ch.get('quirks',[]));sk=sum(t['points'] for t in ch['skills'])
    total=primary+sec+ad+dis+q+sk
    assert total==ch['points_total'],(ch['id'],total,ch['points_total'])
    assert dis>=-50 and len(ch.get('quirks',[]))<=5
    return dict(primary=primary,secondary=sec,advantages=ad,disadvantages=dis,quirks=q,skills=sk,total=total)

def implant_inventory(ch):
    rows = []
    price = 0
    unknown = []
    classes = DATA['implants']['meta']['chrome_classes']
    for custom, specs in ((False, ch.get('implants', [])), (True, ch.get('implants_custom', []))):
        for spec in specs:
            imp = spec if custom else INDEX['implants'][spec['id']]
            cls = spec.get('class', 'стандартный')
            grade = classes[cls]
            fee = (imp.get('install') if custom else I.install_fee(imp)) or 0
            base = imp.get('cost')
            cost = None if base is None else base * grade.get('price_mult', grade.get('cost_mult', 1)) + fee
            name = imp.get('name_ru', imp.get('name', spec['id']))
            if cost is None:
                unknown.append(name)
            price += fee if cost is None else cost
            rows.append(dict(id=spec['id'], name=name, cls=cls, cost=cost, category=imp.get('category','телесный'),
                             switchable=bool(spec.get('switchable')), spec=spec, imp=imp, custom=custom))
    return dict(rows=rows, price=price, unknown=unknown)

def implant_trait(old):
    name=old.findtext('name')
    aliases={
        'Cable Jack':'Telecommunication', 'Telecommunication (Radio)':'Telecommunication',
        'Protected Sense (Hearing)':'Protected Sense (@Sense@)',
        'Accessory':'Accessory (@Tool@)', 'Draining':'Draining (@Substance@)',
        'Resistant to Ingested Poison (+8)':'Resistant',
        'Striker, Cutting (Forearm)':'Striker, Cutting (@Body Part@)',
    }
    template=aliases.get(name,name)
    matches=[node for node in TRAITS if node.findtext('name')==template]
    if len(matches)!=1: raise ValueError(('Компонент импланта',template,len(matches)))
    e=copy.deepcopy(matches[0])
    if name=='Cable Jack':
        e=copy.deepcopy(JACK)
        return e
    if name=='Telecommunication (Radio)': select_option(e,'Радио (Radio)')
    if name=='Arm ST': select_option(e,'Только одна рука')
    if name=='Resistant to Ingested Poison (+8)':
        select_option(e,'@Частые:'); select_option(e,'+8 ко всем')
    if name=='Draining': select_option(e,'Исключительное (Rare)')
    labels={'Accessory':('Accessory (HUD)','Аксессуар (дисплей)'),
            'Draining':('Draining (Sandy)','Истощение (ускоритель)'),
            'Striker, Cutting (Forearm)':(name,'Естественное оружие, режущее (предплечье)')}
    display,ru=labels.get(name,(name,old.findtext('name-loc',name)))
    set_text(e,'name',display);set_text(e,'name-loc',ru)
    for field in ('levels','notes'):
        if old.find(field) is not None: set_text(e,field,old.findtext(field))
    for m in old.findall('modifier'):
        if m.get('enabled')=='no': continue
        match=next((v for v in e.findall('modifier') if v.findtext('name')==m.findtext('name') and v.findtext('cost')==m.findtext('cost')),None)
        if match is None: e.append(copy.deepcopy(m))
        else: match.set('enabled','yes')
    # Зоны защиты и режимы атаки параметризованы в каталоге кампании.
    for field in ('dr_bonus','melee_weapon','ranged_weapon'):
        children=old.findall(field)
        if children:
            for v in e.findall(field): e.remove(v)
            for v in children: e.append(copy.deepcopy(v))
    return e

def implant_xml(row):
    if row['custom']:
        e=ET.Element('advantage_container',open='no',type='meta trait')
        set_text(e,'name',row['name']);set_text(e,'reference',row['imp'].get('reference',''))
        for t in row['imp'].get('traits',[]):e.append(trait(t))
    else:
        e=parse_fragment(I.render_implant(row['imp'], with_art=False)).find('advantage_container')
    for old in e.findall('advantage'):
        e.replace(old,implant_trait(old))
    if row['id']=='advanced-mantis-blades':
        # Ограничение access_only_implant: +4 ST только этим клинкам.
        for adv in e.findall('.//advantage'):
            for b in adv.findall('attribute_bonus'):adv.remove(b)
            for label in ('name','name-loc'):
                node=adv.find(label)
                if node is not None and node.text:node.text=re.sub(r'@[^@]+@','Forearm' if label=='name' else 'предплечье',node.text)
    if row['id']=='multimicroimotoric-hands':
        # B59: HMD улучшает только DX-based действия, не обычную Surgery/IQ.
        for adv in e.findall('.//advantage'):
            for bonus in adv.findall('skill_bonus'):adv.remove(bonus)
        set_text(e,'description-loc','High Manual Dexterity 1: +1 только к DX-based тонким операциям (B59). Обычная Surgery/IQ не меняется. Применять вручную при броске, основанном на DX.')
    if row['spec'].get('side')=='right':
        for loc in e.findall('.//dr_bonus/location'):
            loc.text='right hand'
    if row['switchable']:
        # Выключено в исходной сцене. stopped=yes — штатный переключатель
        # Mentor для исходного состояния сцены.
        for adv in e.findall('.//advantage'):adv.set('stopped','yes')
    e.set('data-id',row['id'])
    detail=row['spec'].get('notes','')
    if isinstance(detail,list):detail=' '.join(detail)
    set_text(e,'notes',f"Класс: {row['cls']}. Категория: {row['category']}. Изделие с установкой: {money(row['cost'])}. {detail}")
    return e

def zero_container(parent,name):
    e=ET.SubElement(parent,'advantage_container',open='yes')
    set_text(e,'name',name)
    m=ET.SubElement(e,'modifier',version='1',enabled='yes')
    set_text(m,'name','Не тратит очки персонажа — правила кампании')
    cost=set_text(m,'cost',-100);cost.set('type','percentage');set_text(m,'affects','total')
    return e

def root_xml(ch,cc):
    e=ET.Element('character',version='2')
    for k,v in {'created_date':'22.11.2026','modified_date':'23.11.2026'}.items():set_text(e,k,v)
    profile=ET.SubElement(e,'profile')
    flavor=[x for x in ch.get('notes',[]) if not re.match(r'Атрибуты|Хром|Рабочие навыки|Переключаемого',x)]
    for k,v in {'name':ch['name'],'player_name':'НПС','campaign':'Час до Полуночи — 2121','tech_level':10,'title':ch['role'],'race':'Человек','sm':0,'notes':(flavor[0] if flavor else ch['role'])}.items():set_text(profile,k,v)
    a=ch['attributes'];s=ch['secondary']
    fields={**a,'hp':s['hp']-a['st'],'fp':s['fp']-a['ht'],'will':s['will']-a['iq'],'perception':s['per']-a['iq'],'speed':s['basic_speed']-(a['dx']+a['ht'])/4,'move':s['basic_move']-math.floor(s['basic_speed']),'total_points':ch['points_total'],'earn_points':0,'disadvantages_threshold':-50,'quirks_threshold':-5}
    for k,v in fields.items():set_text(e,k,v)
    for tag in ('hp_lost','fp_lost','condition_list','spell_list'):set_text(e,tag,'')
    al=ET.SubElement(e,'advantage_list')
    implants=zero_container(al,'Импланты')
    for row in cc['rows']:implants.append(implant_xml(row))
    brawl=next((sk for sk in ch['skills'] if sk['name']=='Brawling'),None)
    brawl_bonus=1 if brawl and skill_level(brawl,ch)>=ch['attributes']['dx']+2 else 0
    for cont in implants.findall('advantage_container'):
        if cont.get('data-id')=='shark-teeth-graft' and brawl_bonus:
            for dmg in cont.findall('.//melee_weapon/damage'):dmg.text='thr-1:+1 cut'
        if cont.get('data-id')=='advanced-mantis-blades':
            for weapon in cont.findall('.//melee_weapon'):
                set_text(weapon,'self_strength',ch['attributes']['st']+4)
                set_text(weapon,'damage',f'thr:+{1+brawl_bonus} cut(10)')
                set_text(weapon,'notes','ST тела +4 только для клинков; +1/кубик Striker и +1/кубик от Brawling (правила/06, решение0030).')
    for key,title in [('advantages','Преимущества'),('disadvantages','Недостатки')]:
        group=ET.SubElement(al,'advantage_container',open='yes');set_text(group,'name',title)
        for t in ch[key]:group.append(trait(t))
    if ch.get('scene_traits'):
        scene = zero_container(al, 'Особенности в этой сцене')
        for item in ch['scene_traits']:
            scene.append(trait(item))
    quirks=ET.SubElement(al,'advantage_container',open='yes');set_text(quirks,'name','Причуды')
    for q in ch.get('quirks',[]):
        quirks.append(quirk(q))
    sl=ET.SubElement(e,'skill_list')
    for sk in ch['skills']:sl.append(skill(sk,ch))
    eq=ET.SubElement(e,'equipment_list')
    for item in ch.get('equipment',[]):eq.append(equipment(item))
    for item in ch.get('equipment_custom',[]):eq.append(custom_equipment(item))
    rifles=[it for it in eq.findall('equipment') if it.get('data-source')=='weapons' and G.spec_of(INDEX['weapons'][it.get('data-id')])=='Rifle']
    if rifles:
        rifle=rifles[0]
        for spec in ch.get('equipment',[]):
            if spec['source']!='attachments':continue
            if spec['id'].startswith('targeting_'):
                bonus=INDEX['attachments'][spec['id']]['skill_bonus']
                for d in rifle.findall('ranged_weapon/default/modifier'):d.text=str(int(d.text)+bonus)
                set_text(rifle,'notes',rifle.findtext('notes','')+f' Targeting: +{bonus} к броску этой винтовкой уже учтён; требуется HUD-связь. Уровень самого навыка не меняется.')
            if spec['id']=='smartgrip':
                for d in rifle.findall('ranged_weapon/strength'):d.text=re.sub(r'\d+',lambda m:str(int(m.group())-1),d.text,count=1)
                for it in eq.findall('equipment'):
                    if it.get('data-id')=='smartgrip':
                        for m in it.findall('equipment_modifier'):it.remove(m)
    if ch.get('armor_dx_penalty'):
        # Штраф относится к надетому комплекту; цена и базовый DX не меняются.
        suits=[it for it in eq.findall('equipment') if it.get('data-source')=='armor' and it.get('state')=='equipped']
        assert suits
        b=ET.SubElement(suits[0],'attribute_bonus');set_text(b,'attribute','dx');set_text(b,'amount',ch['armor_dx_penalty'])
        # B286 — штраф DX-броскам. Он не покупает пониженную Basic Speed;
        # компенсируем автоматическое производное изменение движка Mentor.
        b=ET.SubElement(suits[0],'attribute_bonus');set_text(b,'attribute','speed');set_text(b,'amount',-ch['armor_dx_penalty']/4)
        set_text(suits[0],'notes',suits[0].findtext('notes','')+' Многослойность: −1 DX, B286; штраф исчезает, если снять внешний слой (удалить этот бонус).')
    set_text(e,'notes','\n\n'.join(ch.get('notes',[]) + ch.get('source_templates',[]) + ch.get('play_notes',[])))
    return e

def serialize(e):
    # HTML-парсер Mentor не понимает самозакрывающиеся произвольные теги.
    for child in e.iter():
        if child.text is None and len(child)==0:child.text=''
    return '<!--?xml version="1.0" encoding="UTF-8" ?-->\n'+ET.tostring(e,encoding='unicode',pretty_print=True)

def md_character(ch,cp,cc,e):
    a=ch['attributes'];s=ch['secondary'];eq=e.find('equipment_list')
    cost=sum(num(x.findtext('value'))*num(x.findtext('quantity'),1) for x in eq)
    weight=sum(num(x.findtext('weight'))*num(x.findtext('quantity'),1) for x in eq if x.get('state')!='not carried')
    lines=[f"# {ch['name']} — {ch['points_total']} очков",'',ch['role'],'',' '.join(ch.get('notes',[])),'',f"[Готовый лист Mentor](mentor/{ch['id']}.gmentor.xml)",'',f"ST {a['st']} · DX {a['dx']} · IQ {a['iq']} · HT {a['ht']} · HP {s['hp']} · FP {s['fp']} · Will {s['will']} · Per {s['per']} · Speed {s['basic_speed']} · Move {s['basic_move']}.",'','Характеристики выше — оплаченная база, до бонусов имплантов, брони и нагрузки. Рабочие бонусы имплантов находятся в XML; условные эффекты описаны у соответствующей черты.','',f"Расчёт: характеристики {cp['primary']:g} + вторичные {cp['secondary']:g} + преимущества {cp['advantages']:g} + навыки {cp['skills']:g} + недостатки ({cp['disadvantages']:g}) + причуды ({cp['quirks']:g}) = **{cp['total']:g}**.",'','## Навыки','', '| Навык | Базовый уровень | Очки |','|---|---:|---:|']
    for sk, card in zip(ch['skills'], e.findall('skill_list/skill'), strict=True):
        lines.append(f"| {sk.get('name_ru',sk['name'])} | {level_with_defaults(sk,ch,card)} | {sk['points']} |")
    for key,title in [('advantages','Преимущества'),('disadvantages','Недостатки'),('scene_traits','Особенности в этой сцене')]:
        if ch.get(key):
            lines+=['',f'## {title}','']
            for t in ch[key]:lines.append(f"- {t.get('name_ru',t['name'])} [{t['points']}]. {t.get('notes','')} ({t.get('reference','')})")
    lines+=['','## Импланты','','| Имплант | Класс | Цена с установкой |','|---|---|---:|']
    for r in cc['rows']: lines.append(f"| {r['name']} | {r['cls']} | {money(r['cost'])} |")
    if cc['unknown']:lines+=['','Неопределённые расходы: '+', '.join(cc['unknown'])+'. Их стоимость не заменена нулём и не включена в итог.']
    lines+=['','## Снаряжение','', '| Предмет | Количество | Состояние | Цена единицы | Вес единицы, фунты |','|---|---:|---|---:|---:|']
    unknown_gear=[]
    for it in eq:
        value=it.findtext('value')
        if value in (None,'','None'):unknown_gear.append(it.findtext('description'))
        lines.append(f"| {it.findtext('description')} | {it.findtext('quantity','1')} | {it.get('state')} | {money(None if value in (None,'','None') else num(value))} | {it.findtext('weight','—')} |")
    lines+=['',f"Носимый вес: **{weight:g} фунта**. Известная стоимость снаряжения: **{money(cost)}**; известная стоимость имплантов: **{money(cc['price'])}**. Это инвентарь НПС на момент встречи, не расчёт стартового богатства игрока. Для казённого имущества право собственности остаётся у организации."]
    if unknown_gear:lines+=['','Цена не найдена и не включена в итог: '+', '.join(unknown_gear)+'. Масса и боевое применение этих предметов определены.']
    lines+=['','## Применение за столом','']
    lines+=ch.get('play_notes',[])
    lines+=['','## Источники и адаптация','']+['- '+x for x in ch.get('source_templates',[])]
    return '\n'.join(lines)+'\n',dict(gear_cost=cost,carried_weight=weight)

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    chars=[]
    for name in ('mako.yaml','specialists.yaml','specops.yaml'):
        d=yaml.safe_load((PACK/name).read_text(encoding='utf-8'));chars.extend(d['characters'])
    assert len(chars)==7
    audit=[]
    for ch in chars:
        cp=points(ch);cc=implant_inventory(ch);e=root_xml(ch,cc);text=serialize(e)
        ET.fromstring(text.encode('utf8'))
        assert not re.search(r'<[\w-]+[^>]*?/>',text),'Самозакрывающийся тег'
        (OUT/(ch['id']+'.gmentor.xml')).write_text(text,encoding='utf-8',newline='\n')
        md,inventory=md_character(ch,cp,cc,e)
        (PACK/(ch['id']+'.md')).write_text(md,encoding='utf-8')
        audit.append(dict(id=ch['id'],name=ch['name'],points=cp,implant_cost=cc['price'],unknown_implant_prices=cc['unknown'],**inventory,sha256=hashlib.sha256(text.encode()).hexdigest()))
        print(ch['id'],cp['total'],'CP')
    (PACK/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':main()
