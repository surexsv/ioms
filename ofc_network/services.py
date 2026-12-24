"""OFC Network helpers."""

import re

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from ofc_network.models import (
    Completeness,
    OfcCable,
    OfcEnclosure,
    OfcEnclosureCable,
    OfcFiberCore,
    OfcFiberSplice,
    OfcPole,
    PLANNED_NETWORK_KM,
    TIA598_COLOURS,
)


def next_asset_number(prefix, model, field_name, width=6):
    prefix = (prefix or '').upper()
    pattern = re.compile(rf'^{re.escape(prefix)}(\d+)$', re.IGNORECASE)
    max_n = 0
    for value in model.objects.filter(**{f'{field_name}__istartswith': prefix}).values_list(
        field_name, flat=True,
    ):
        m = pattern.match(value or '')
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f'{prefix}{max_n + 1:0{width}d}'


def next_infocl_number(width=5):
    prefix = 'INFOCL'
    pattern = re.compile(rf'^{prefix}(\d+)$', re.IGNORECASE)
    max_n = 0
    for value in OfcEnclosure.objects.filter(enclosure_number__istartswith=prefix).values_list(
        'enclosure_number', flat=True,
    ):
        m = pattern.match(value or '')
        if m:
            max_n = max(max_n, int(m.group(1)))
    return f'{prefix}{max_n + 1:0{width}d}'


def sync_cable_cores(cable):
    if not cable or not cable.pk:
        return
    count = int(cable.fiber_count or 0)
    existing = {c.core_number: c for c in cable.cores.all()}
    keep = set()
    for n in range(1, count + 1):
        colour_idx = (n - 1) % 12
        tube = ((n - 1) // 12) + 1
        code, name = TIA598_COLOURS[colour_idx]
        keep.add(n)
        core = existing.get(n)
        if core:
            if core.colour_code != code or core.colour_name != name or core.tube_number != tube:
                core.colour_code = code
                core.colour_name = name
                core.tube_number = tube
                core.save(update_fields=['colour_code', 'colour_name', 'tube_number'])
        else:
            OfcFiberCore.objects.create(
                cable=cable, core_number=n, tube_number=tube, colour_code=code, colour_name=name,
            )
    for n, core in existing.items():
        if n not in keep and not core.splices_as_a.exists() and not core.splices_as_b.exists():
            core.delete()


def cores_used_in_enclosure(enclosure):
    used = set()
    for a_id, b_id in OfcFiberSplice.objects.filter(enclosure=enclosure).values_list(
        'core_a_id', 'core_b_id',
    ):
        if a_id:
            used.add(a_id)
        if b_id:
            used.add(b_id)
    return used


def free_cores_queryset(enclosure):
    cable_ids = OfcEnclosureCable.objects.filter(enclosure=enclosure).values_list('cable_id', flat=True)
    used = cores_used_in_enclosure(enclosure)
    qs = OfcFiberCore.objects.filter(cable_id__in=cable_ids).select_related('cable')
    if used:
        qs = qs.exclude(pk__in=used)
    return qs.order_by('cable__cable_number', 'core_number')


def enclosure_fiber_map(enclosure):
    presences = list(
        OfcEnclosureCable.objects.filter(enclosure=enclosure)
        .select_related('cable')
        .prefetch_related('cable__cores')
        .order_by('cable__cable_number')
    )
    splices = list(
        OfcFiberSplice.objects.filter(enclosure=enclosure)
        .select_related('core_a', 'core_a__cable', 'core_b', 'core_b__cable')
        .order_by('core_a__cable__cable_number', 'core_a__core_number')
    )
    partner = {}
    status_by_core = {}
    for s in splices:
        status_by_core[s.core_a_id] = s
        if s.core_b_id:
            status_by_core[s.core_b_id] = s
            partner[s.core_a_id] = s.core_b
            partner[s.core_b_id] = s.core_a
    rows = []
    free = connected = capped = reserved = 0
    for presence in presences:
        for core in presence.cable.cores.all():
            splice = status_by_core.get(core.pk)
            if splice is None:
                state = 'FREE'
                free += 1
                other = None
            else:
                state = splice.status
                other = partner.get(core.pk)
                if state == OfcFiberSplice.STATUS_CONNECTED:
                    connected += 1
                elif state == OfcFiberSplice.STATUS_CAPPED:
                    capped += 1
                else:
                    reserved += 1
            rows.append({
                'cable': presence.cable,
                'core': core,
                'state': state,
                'splice': splice,
                'other_core': other,
            })
    return {
        'presences': presences,
        'rows': rows,
        'splices': splices,
        'summary': {
            'cable_count': len(presences),
            'core_count': len(rows),
            'free': free,
            'connected': connected,
            'capped': capped,
            'reserved': reserved,
        },
    }


@transaction.atomic
def save_splice(splice, *, user=None):
    splice.full_clean()
    enclosure = splice.enclosure
    used = cores_used_in_enclosure(enclosure)
    if splice.pk:
        old = OfcFiberSplice.objects.filter(pk=splice.pk).values_list('core_a_id', 'core_b_id').first()
        if old:
            used.discard(old[0])
            used.discard(old[1])
    present = set(
        OfcEnclosureCable.objects.filter(enclosure=enclosure).values_list('cable_id', flat=True)
    )
    if splice.core_a.cable_id not in present:
        raise ValidationError('Core A cable is not linked to this enclosure.')
    if splice.core_b_id and splice.core_b.cable_id not in present:
        raise ValidationError('Core B cable is not linked to this enclosure.')
    if splice.core_a_id in used:
        raise ValidationError(f'{splice.core_a.path_label} is already used in this enclosure.')
    if splice.core_b_id and splice.core_b_id in used:
        raise ValidationError(f'{splice.core_b.path_label} is already used in this enclosure.')
    if user and not splice.created_by_id:
        splice.created_by = user
    splice.save()
    return splice


def dashboard_stats():
    enc = OfcEnclosure.objects.all()
    linked_ids = set(OfcEnclosureCable.objects.values_list('enclosure_id', flat=True))
    spliced_ids = set(OfcFiberSplice.objects.values_list('enclosure_id', flat=True))
    without_cables = enc.exclude(pk__in=linked_ids).count()
    with_cables_no_splice = len(linked_ids - spliced_ids)
    return {
        'planned_km': PLANNED_NETWORK_KM,
        'enclosure_count': enc.count(),
        'partial': enc.filter(status='PARTIAL').count(),
        'active': enc.filter(status='ACTIVE').count(),
        'incomplete': enc.filter(
            Q(completeness=Completeness.INCOMPLETE) | Q(completeness=Completeness.PARTIAL),
        ).count(),
        'ofc_pending': without_cables,
        'connectivity_pending': with_cables_no_splice,
        'pole_count': OfcPole.objects.count(),
        'cable_count': OfcCable.objects.count(),
        'recent_enclosures': list(enc.select_related('pole').order_by('-modified_at')[:10]),
    }
