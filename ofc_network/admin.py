from django.contrib import admin

from ofc_network.models import (
    OfcCable,
    OfcEnclosure,
    OfcEnclosureCable,
    OfcFiberCore,
    OfcFiberSplice,
    OfcPole,
)


class FiberCoreInline(admin.TabularInline):
    model = OfcFiberCore
    extra = 0
    readonly_fields = ('core_number', 'tube_number', 'colour_code', 'colour_name')
    can_delete = False


@admin.register(OfcPole)
class OfcPoleAdmin(admin.ModelAdmin):
    list_display = ('pole_number', 'status', 'location_address', 'created_at')
    search_fields = ('pole_number', 'location_address')


@admin.register(OfcEnclosure)
class OfcEnclosureAdmin(admin.ModelAdmin):
    list_display = (
        'enclosure_number', 'enclosure_code', 'pole', 'area', 'road', 'status', 'completeness',
    )
    list_filter = ('status', 'completeness', 'enclosure_type')
    search_fields = ('enclosure_number', 'enclosure_code', 'area', 'road', 'landmark', 'pole__pole_number')
    raw_id_fields = ('pole',)


@admin.register(OfcCable)
class OfcCableAdmin(admin.ModelAdmin):
    list_display = ('cable_number', 'fiber_count', 'status', 'created_at')
    list_filter = ('fiber_count', 'status')
    search_fields = ('cable_number', 'label')
    inlines = [FiberCoreInline]


@admin.register(OfcEnclosureCable)
class OfcEnclosureCableAdmin(admin.ModelAdmin):
    list_display = ('enclosure', 'cable', 'added_at')
    raw_id_fields = ('enclosure', 'cable')


@admin.register(OfcFiberSplice)
class OfcFiberSpliceAdmin(admin.ModelAdmin):
    list_display = ('enclosure', 'connectivity_type', 'status', 'core_a', 'core_b', 'created_at')
    list_filter = ('connectivity_type', 'status')
    raw_id_fields = ('enclosure', 'core_a', 'core_b')
