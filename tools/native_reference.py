"""Build the private read-only list from the same checkout as the editable cards."""
import json
import re


def native_reference(game, catalog):
    src = game / "Source/RivalRites/Private"
    editable = {v["id"]: v for v in catalog["verses"]}
    design = json.loads((game / "SourceData/Verses/collectible-set.design.json").read_bytes())
    rows = []
    for v in design["verses"]:
        other = editable.get(v["id"])
        if other:
            for left, right in (("title","name"), ("benefit","text"), ("power","power"),
                                ("tier","tier"), ("traits","traits"), ("faction","faction")):
                if v[left] != other[right]:
                    raise ValueError(f"{v['id']} disagrees with collectible set on {left}")
            continue
        rows.append(dict(id=v["id"], name=v["title"], text=v["benefit"], power=v["power"],
                         group="Collectible", detail=" · ".join([v["faction"], v["tier"], *v["traits"]])))
    rites = (src / "Verses/RR_RiteCatalog.inl").read_text(encoding="utf-8-sig")
    for key, name, power, text in re.findall(r'RR_RITE\("([^"]+)", "([^"]+)", (\d+), [^,]+, "[^"]+", [^,]+, "([^"]+)"\)', rites):
        if key.startswith("StarterScroll:"):
            rows.append(dict(id=key, name=name, power=int(power), text=text, group="Legacy scroll", detail=key.split(":")[1]))
        elif (editable[key]["name"], editable[key]["power"], editable[key]["text"]) != (name,int(power),text):
            raise ValueError(f"{key} disagrees with native ability")
    rewards = (src / "Match/RR_MawRewards.cpp").read_text(encoding="utf-8-sig")
    formats = {"SpawnResourceOozes":"Spawn up to {} resource oozes.", "GainFavor":"Gain {} Favor.",
               "HealAllies":"Heal allied units for {}.", "IncreaseTileRecoveryPercent":"Increase tile recovery by {}%."}
    for act, key, name, op, amount in re.findall(r'\{(\d+),TEXT\("([^"]+)"\),TEXT\("([^"]+)"\),Op::(\w+),(\d+),', rewards):
        rows.append(dict(id=key, name=name, power=3 if int(act)<=3 else 5 if int(act)<=5 else 7,
                         text=formats[op].format(amount), group="Maw campaign", detail=f"Gusect · Act {act}"))
    if len(rows)!=53 or len(set(editable).union(v["id"] for v in rows))!=163:
        raise ValueError("Unexpected native catalog coverage. Review the Unreal source before releasing.")
    return rows
