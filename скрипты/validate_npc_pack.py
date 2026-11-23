#!/usr/bin/env python3
"""Проверяет исходники НПС, выгрузку и результат реального движка Mentor."""
import hashlib, json, re
from lxml import etree as ET
import yaml
import render_npc_pack as N

def main():
    chars=[]
    for file in ('mako.yaml','specialists.yaml','specops.yaml'):
        chars+=yaml.safe_load((N.PACK/file).read_text(encoding='utf-8'))['characters']
    assert len(chars)==7 and len({c['id'] for c in chars})==7
    proof=json.loads((N.PACK/'verification.json').read_text(encoding='utf-8'))
    proof={x['file'].replace('.gmentor.xml',''):x for x in proof['results']}
    count=0
    for c in chars:
        cp=N.points(c)
        f=N.OUT/(c['id']+'.gmentor.xml');raw=f.read_bytes()
        root=ET.fromstring(raw);assert root.tag=='character' and root.get('version')=='2'
        assert not re.search(rb'<[\w-]+[^>]*?/>',raw)
        p=proof[c['id']]
        assert p['sha256']==hashlib.sha256(raw).hexdigest(),(c['id'],'устарела браузерная проверка')
        assert p['left']==['0'] and p['total']==str(c['points_total']) and not p['errors']
        assert int(p['quirks'])==-len(c['quirks']),(c['id'],'неверный счётчик причуд')
        attrs=dict(p['attributes'])
        for key in ('st','dx','iq','ht'):
            expected=c['attributes'][key]+(c.get('armor_dx_penalty',0) if key=='dx' else 0)
            assert float(attrs[key+'_result'])==expected,(c['id'],key,attrs[key+'_result'],expected)
        assert float(attrs['speed_result'])==c['secondary']['basic_speed']
        if p['boosted_speed'] is not None:
            assert float(p['boosted_speed'])==c['secondary']['basic_speed']+1
        runtime={(s['name'],s.get('spec') or ''):s for s in p['skills']}
        assert len(runtime)==len(c['skills'])
        def matches(node,value):
            if node is None or node.get('compare')=='is anything':return True
            label=(node.text or '').lower();value=value.lower()
            return value.startswith(label) if node.get('compare')=='starts with' else value==label
        bonuses=root.xpath('.//advantage[not(@stopped="yes")]/skill_bonus | .//equipment[@state="equipped"]/skill_bonus')
        carried=sum(N.num(e.findtext('weight'))*N.num(e.findtext('quantity'),1) for e in root.findall('equipment_list/equipment') if e.get('state')!='not carried')
        lift=round(c['attributes']['st']**2/5)
        enc=next((i for i,m in enumerate((1,2,3,6,10)) if carried<=lift*m),4)
        xmlskills={(s.findtext('name'),s.findtext('specialization') or ''):s for s in root.findall('skill_list/skill')}
        for sk in c['skills']:
            xmlskill=xmlskills[(sk['name'],sk.get('specialization') or '')]
            level=N.level_with_defaults(sk,c,xmlskill,c.get('armor_dx_penalty',0))
            level-=enc*int(xmlskill.findtext('encumbrance_penalty_multiplier','0'))
            for bonus in bonuses:
                if matches(bonus.find('name'),sk['name']) and matches(bonus.find('specialization'),sk.get('specialization') or ''):
                    amount=bonus.find('amount');mult=int(bonus.getparent().findtext('levels','1')) if amount.get('per_level')=='yes' else 1
                    level+=int(amount.text)*mult
            got=runtime[(sk['name'],sk.get('specialization') or '')]
            assert int(got['level'])==level,(c['id'],sk['name'],got['level'],level)
            assert int(got['point'])==sk['points']
        assert not root.xpath('.//gc-script | .//*[@data-chrome or @data-body]')
        assert not re.search(r'хром\s*2[.,]0|диссонанс|телесная нагрузка|тир отторжения|шиза', ''.join(root.itertext()), re.I)
        quirks = root.xpath('./advantage_list/advantage_container[name="Причуды"]/advantage')
        assert [item.findtext('name-loc') for item in quirks] == c['quirks']
        assert all(item.findtext('name') == '[quirk]' for item in quirks)
        assert len(root.xpath('./advantage_list/advantage_container[name="Особенности в этой сцене"]/advantage')) == len(c.get('scene_traits', []))
        assert sum(int(x.findtext('points','0')) for x in root.findall('skill_list/skill'))==cp['skills']
        assert all(w['level'] and int(w['level'])>0 for w in p['weapons'])
        for eq in root.findall('equipment_list/equipment'):
            assert eq.get('state') in ('equipped','carried','not carried')
        count+=1
        print(f"{c['id']}: {cp['total']:g} CP; все {len(c['skills'])} навыков и импорт подтверждены")
    print(f'НПС: {count}; ошибок нет. Разные бюджеты разрешены решением0105.')

if __name__=='__main__':main()
