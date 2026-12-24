from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render

from accounts.decorators import module_required

from ofc_network.forms import (
    OfcCableForm,
    OfcEnclosureCableForm,
    OfcEnclosureForm,
    OfcFiberSpliceForm,
    OfcPoleQuickForm,
)
from ofc_network.models import AssetStatus, OfcCable, OfcEnclosure, OfcEnclosureCable, OfcFiberSplice, OfcPole
from ofc_network.permissions import MODULE_OFC_NETWORK, can_manage_ofc, can_view_ofc
from ofc_network.services import dashboard_stats, enclosure_fiber_map


def _deny(request):
    messages.error(request, 'You do not have access to OFC Network.')
    return redirect('login')


@module_required(MODULE_OFC_NETWORK)
def ofc_dashboard(request):
    if not can_view_ofc(request.user):
        return _deny(request)
    return render(request, 'ofc_network/dashboard.html', {
        'stats': dashboard_stats(),
        'can_manage': can_manage_ofc(request.user),
    })


@module_required(MODULE_OFC_NETWORK)
def enclosure_list(request):
    if not can_view_ofc(request.user):
        return _deny(request)
    qs = OfcEnclosure.objects.select_related('pole', 'created_by').all()
    view = request.GET.get('view', '').strip()
    status = request.GET.get('status', '').strip()
    q = request.GET.get('q', '').strip()
    if view == 'mine':
        qs = qs.filter(created_by=request.user)
    elif view == 'partial':
        qs = qs.filter(status='PARTIAL')
    elif view == 'ofc_pending':
        qs = qs.exclude(pk__in=OfcEnclosureCable.objects.values_list('enclosure_id', flat=True))
    elif view == 'connectivity_pending':
        linked = set(OfcEnclosureCable.objects.values_list('enclosure_id', flat=True))
        spliced = set(OfcFiberSplice.objects.values_list('enclosure_id', flat=True))
        qs = qs.filter(pk__in=(linked - spliced))
    if status:
        qs = qs.filter(status=status)
    if q:
        qs = qs.filter(
            Q(enclosure_number__icontains=q)
            | Q(enclosure_code__icontains=q)
            | Q(area__icontains=q)
            | Q(road__icontains=q)
            | Q(landmark__icontains=q)
            | Q(pole__pole_number__icontains=q)
            | Q(remarks__icontains=q)
        )
    return render(request, 'ofc_network/enclosure_list.html', {
        'enclosures': qs[:500],
        'can_manage': can_manage_ofc(request.user),
        'q': q,
        'status_filter': status,
        'view': view,
        'status_choices': AssetStatus.choices,
    })


@module_required(MODULE_OFC_NETWORK)
def enclosure_create(request):
    if not can_manage_ofc(request.user):
        messages.error(request, 'You cannot create enclosures.')
        return redirect('ofc_enclosure_list')
    if request.method == 'POST':
        form = OfcEnclosureForm(request.POST)
        if form.is_valid():
            enc = form.save(commit=False)
            enc.created_by = request.user
            enc.modified_by = request.user
            if not enc.status:
                enc.status = AssetStatus.PARTIAL
            enc.save()
            messages.success(request, f'Enclosure {enc.enclosure_number} saved. You can add OFC later.')
            return redirect('ofc_enclosure_detail', pk=enc.pk)
    else:
        form = OfcEnclosureForm()
    return render(request, 'ofc_network/enclosure_form.html', {
        'form': form,
        'title': 'Add Enclosure',
        'can_manage': True,
    })


@module_required(MODULE_OFC_NETWORK)
def enclosure_edit(request, pk):
    if not can_manage_ofc(request.user):
        messages.error(request, 'You cannot edit enclosures.')
        return redirect('ofc_enclosure_list')
    enc = get_object_or_404(OfcEnclosure, pk=pk)
    if request.method == 'POST':
        form = OfcEnclosureForm(request.POST, instance=enc)
        if form.is_valid():
            enc = form.save(commit=False)
            enc.modified_by = request.user
            enc.save()
            messages.success(request, f'Enclosure {enc.enclosure_number} updated.')
            return redirect('ofc_enclosure_detail', pk=enc.pk)
    else:
        form = OfcEnclosureForm(instance=enc)
    return render(request, 'ofc_network/enclosure_form.html', {
        'form': form,
        'title': f'Edit {enc.enclosure_number}',
        'enclosure': enc,
        'can_manage': True,
    })


@module_required(MODULE_OFC_NETWORK)
def enclosure_detail(request, pk):
    if not can_view_ofc(request.user):
        return _deny(request)
    enc = get_object_or_404(OfcEnclosure.objects.select_related('pole'), pk=pk)
    manage = can_manage_ofc(request.user)
    link_form = OfcEnclosureCableForm(enclosure=enc)
    splice_form = OfcFiberSpliceForm(enclosure=enc)
    cable_form = OfcCableForm()

    if request.method == 'POST' and manage:
        action = request.POST.get('action', '')
        if action == 'link_cable':
            link_form = OfcEnclosureCableForm(request.POST, enclosure=enc)
            if link_form.is_valid():
                presence = link_form.save(commit=False)
                presence.enclosure = enc
                presence.added_by = request.user
                presence.save()
                messages.success(request, f'Linked {presence.cable.cable_number}.')
                return redirect('ofc_enclosure_detail', pk=enc.pk)
        elif action == 'quick_cable':
            cable_form = OfcCableForm(request.POST)
            if cable_form.is_valid():
                cable = cable_form.save(commit=False)
                cable.created_by = request.user
                cable.modified_by = request.user
                cable.save()
                OfcEnclosureCable.objects.get_or_create(
                    enclosure=enc, cable=cable, defaults={'added_by': request.user},
                )
                messages.success(request, f'Cable {cable.cable_number} created and linked.')
                return redirect('ofc_enclosure_detail', pk=enc.pk)
        elif action == 'unlink_cable':
            presence = get_object_or_404(
                OfcEnclosureCable, pk=request.POST.get('presence_id'), enclosure=enc,
            )
            cable = presence.cable
            if OfcFiberSplice.objects.filter(enclosure=enc).filter(
                Q(core_a__cable=cable) | Q(core_b__cable=cable)
            ).exists():
                messages.error(request, 'Remove connectivity for this cable first.')
            else:
                presence.delete()
                messages.success(request, f'Unlinked {cable.cable_number}.')
            return redirect('ofc_enclosure_detail', pk=enc.pk)
        elif action == 'add_splice':
            splice_form = OfcFiberSpliceForm(request.POST, enclosure=enc)
            if splice_form.is_valid():
                try:
                    splice_form.save(user=request.user)
                    messages.success(request, 'Connectivity saved.')
                    return redirect('ofc_enclosure_detail', pk=enc.pk)
                except ValidationError as exc:
                    messages.error(
                        request,
                        '; '.join(exc.messages) if hasattr(exc, 'messages') else str(exc),
                    )
        elif action == 'delete_splice':
            splice = get_object_or_404(
                OfcFiberSplice, pk=request.POST.get('splice_id'), enclosure=enc,
            )
            splice.delete()
            messages.success(request, 'Connectivity removed.')
            return redirect('ofc_enclosure_detail', pk=enc.pk)

    return render(request, 'ofc_network/enclosure_detail.html', {
        'enclosure': enc,
        'can_manage': manage,
        'fiber': enclosure_fiber_map(enc),
        'link_form': link_form,
        'splice_form': splice_form,
        'cable_form': cable_form,
    })


@module_required(MODULE_OFC_NETWORK)
def pole_list(request):
    if not can_view_ofc(request.user):
        return _deny(request)
    q = request.GET.get('q', '').strip()
    qs = OfcPole.objects.all()
    if q:
        qs = qs.filter(Q(pole_number__icontains=q) | Q(location_address__icontains=q))
    return render(request, 'ofc_network/pole_list.html', {
        'poles': qs,
        'can_manage': can_manage_ofc(request.user),
        'q': q,
    })


@module_required(MODULE_OFC_NETWORK)
def pole_create(request):
    if not can_manage_ofc(request.user):
        messages.error(request, 'You cannot create poles.')
        return redirect('ofc_pole_list')
    if request.method == 'POST':
        form = OfcPoleQuickForm(request.POST)
        if form.is_valid():
            pole = form.save(commit=False)
            pole.created_by = request.user
            pole.modified_by = request.user
            pole.save()
            messages.success(request, f'Pole {pole.pole_number} saved.')
            next_url = request.GET.get('next')
            if next_url:
                return redirect(next_url)
            return redirect('ofc_enclosure_create')
    else:
        form = OfcPoleQuickForm()
    return render(request, 'ofc_network/pole_form.html', {
        'form': form,
        'title': 'Add Pole',
    })


@module_required(MODULE_OFC_NETWORK)
def cable_list(request):
    if not can_view_ofc(request.user):
        return _deny(request)
    q = request.GET.get('q', '').strip()
    qs = OfcCable.objects.all()
    if q:
        qs = qs.filter(Q(cable_number__icontains=q) | Q(label__icontains=q))
    return render(request, 'ofc_network/cable_list.html', {
        'cables': qs,
        'can_manage': can_manage_ofc(request.user),
        'q': q,
    })


@module_required(MODULE_OFC_NETWORK)
def cable_create(request):
    if not can_manage_ofc(request.user):
        messages.error(request, 'You cannot create cables.')
        return redirect('ofc_cable_list')
    if request.method == 'POST':
        form = OfcCableForm(request.POST)
        if form.is_valid():
            cable = form.save(commit=False)
            cable.created_by = request.user
            cable.modified_by = request.user
            cable.save()
            messages.success(request, f'Cable {cable.cable_number} saved ({cable.fiber_count}F).')
            return redirect('ofc_cable_list')
    else:
        form = OfcCableForm()
    return render(request, 'ofc_network/cable_form.html', {
        'form': form,
        'title': 'Add Cable',
    })
