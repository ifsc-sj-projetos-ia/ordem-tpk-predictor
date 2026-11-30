"""The read-only endpoints' bodies: catalog and presets."""

from ordem_tpk.api import schemas
from ordem_tpk.api.context import ApiContext, training_nex_levels
from ordem_tpk.api.sheets import from_sheet
from ordem_tpk.demo.encounter_form import threat_options
from ordem_tpk.demo.labels import CLASS_LABELS, PROTECTION_LABELS, WEAPON_LABELS, label
from ordem_tpk.demo.party_form import protection_options, weapon_options
from ordem_tpk.sheets.presets import catalog_version


def catalog_view(context: ApiContext) -> schemas.CatalogView:
    """Every option the forms offer, for the active catalog.

    ``catalog_view(context).source == "generic"`` without livro/
    """
    catalog, settings = context.demo.catalog, context.demo.settings
    weapons = [
        weapon
        for _, weapon in sorted(catalog.weapons.items())
        if weapon.name not in settings.excluded_weapons
    ]
    return schemas.CatalogView(
        source=catalog_version(context.demo.source.is_real),
        nex_levels=training_nex_levels(context),
        classes=[
            schemas.ClassOption(
                id=name,
                label=label(CLASS_LABELS, name),
                weapons=[w.name for w in weapon_options(catalog, name, settings.excluded_weapons)],
                protections=[p.name for p in protection_options(catalog, name)],
            )
            for name in sorted(catalog.classes)
        ],
        weapons=[
            schemas.WeaponOption(
                id=weapon.name,
                label=label(WEAPON_LABELS, weapon.name),
                damage=f"{weapon.dice}d{weapon.sides}",
                critical=f"{weapon.threat_range}/x{weapon.multiplier}",
                kind=weapon.kind,
            )
            for weapon in weapons
        ],
        protections=[
            schemas.ProtectionOption(
                id=name, label=label(PROTECTION_LABELS, name), defense=protection.defense
            )
            for name, protection in sorted(catalog.protections.items())
        ],
        threats=[
            schemas.ThreatOption(
                id=option.threat_id,
                label=option.display_name,
                challenge_value=option.challenge_value,
                category=context.threat_tags.get(option.threat_id, (None, None))[0],
                element=context.threat_tags.get(option.threat_id, (None, None))[1],
                portrait=threat_portrait(context, option.threat_id),
            )
            for option in threat_options(catalog, context.demo.display_names)
        ],
        limits=schemas.Limits(
            max_threats=settings.max_threats,
            party_size=(min(settings.party_size_weights), max(settings.party_size_weights)),
        ),
        balance=catalog.encounter_balance,
    )


def threat_portrait(context: ApiContext, threat_id: str) -> str | None:
    """The URL of the threat's wiki portrait, when web/public/art has one (docs/adr/0006).

    ``threat_portrait(context, "blood_zombie") == "/art/threats/blood_zombie.webp"``
    """
    relative = f"threats/{threat_id}.webp"
    return f"/art/{relative}" if (context.art_dir / relative).is_file() else None


def presets_view(context: ApiContext) -> schemas.Presets:
    """Ready-made parties and the active catalog's version of each scenario (RF03).

    ``presets_view(context).scenarios[0].threats[0].id == "generic_vd_10"``
    """
    rules = context.demo.settings.character_rules
    version = catalog_version(context.demo.source.is_real)
    return schemas.Presets(
        parties=[
            schemas.PartyPresetView(
                id=party.preset_id,
                label=party.label,
                nex=party.agents[0].nex,
                party=[
                    from_sheet(sheet, rules).model_copy(update={"portrait": portrait})
                    for sheet, portrait in zip(
                        party.agents, party.portraits or (None,) * len(party.agents), strict=True
                    )
                ],
                iconic=party.iconic or None,
            )
            for party in context.parties
        ],
        scenarios=[
            schemas.ScenarioPresetView(
                id=scenario.scenario_id,
                label=scenario.label,
                threats=[
                    schemas.ThreatPick(id=threat_id, count=count)
                    for threat_id, count in scenario.threats[version].items()
                ],
            )
            for scenario in context.scenarios
        ],
    )
