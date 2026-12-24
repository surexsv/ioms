"""OFC Network — enclosure-first field capture + fiber connectivity."""

from django.conf import settings
from django.db import models
from django.utils import timezone


PLANNED_NETWORK_KM = 550

TIA598_COLOURS = (
    ('BLUE', 'Blue'),
    ('ORANGE', 'Orange'),
    ('GREEN', 'Green'),
    ('BROWN', 'Brown'),
    ('SLATE', 'Slate'),
    ('WHITE', 'White'),
    ('RED', 'Red'),
    ('BLACK', 'Black'),
    ('YELLOW', 'Yellow'),
    ('VIOLET', 'Violet'),
    ('ROSE', 'Rose'),
    ('AQUA', 'Aqua'),
)


class AssetStatus(models.TextChoices):
    DRAFT = 'DRAFT', 'Draft'
    PARTIAL = 'PARTIAL', 'Partial'
    SURVEYED = 'SURVEYED', 'Surveyed'
    INSTALLED = 'INSTALLED', 'Installed'
    ACTIVE = 'ACTIVE', 'Active'
    INACTIVE = 'INACTIVE', 'Inactive'
    ABANDONED = 'ABANDONED', 'Abandoned'
    UNDER_MAINTENANCE = 'UNDER_MAINTENANCE', 'Under Maintenance'


class Completeness(models.TextChoices):
    INCOMPLETE = 'INCOMPLETE', 'Incomplete'
    PARTIAL = 'PARTIAL', 'Partial'
    COMPLETE = 'COMPLETE', 'Complete'


def _letters_prefix(value, length=3):
    letters = ''.join(ch for ch in (value or '').upper() if ch.isalpha())
    return (letters + 'XXX')[:length]


def build_enclosure_code(enclosure_number, area, road):
    """INFOCL + first 3 Area + first 3 Road + last 5 digits of enclosure number."""
    number = (enclosure_number or '').strip().upper()
    digits = ''.join(ch for ch in number if ch.isdigit())
    last5 = (digits[-5:] if digits else '00000').zfill(5)[-5:]
    return f'INFOCL{_letters_prefix(area)}{_letters_prefix(road)}{last5}'


class OfcPole(models.Model):
    pole_number = models.CharField(max_length=40, unique=True, db_index=True)
    location_address = models.TextField(blank=True)
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    pole_type = models.CharField(
        max_length=20,
        choices=(('ELECTRICAL', 'Electrical'), ('TELECOM', 'Telecom'), ('OTHER', 'Other')),
        default='ELECTRICAL',
    )
    ownership = models.CharField(max_length=20, blank=True, default='KSEB')
    installed_on = models.DateField(null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=AssetStatus.choices, default=AssetStatus.ACTIVE, db_index=True,
    )
    completeness = models.CharField(
        max_length=20, choices=Completeness.choices, default=Completeness.PARTIAL,
    )
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_poles_created',
    )
    modified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_poles_modified',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    modified_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['pole_number']

    def __str__(self):
        return self.pole_number

    def save(self, *args, **kwargs):
        if self.pole_number:
            self.pole_number = self.pole_number.strip().upper()
        if not self.pole_number:
            from ofc_network.services import next_asset_number
            self.pole_number = next_asset_number('KOC-P-', OfcPole, 'pole_number')
        super().save(*args, **kwargs)


class OfcEnclosure(models.Model):
    """Field-captured enclosure — progressive / part-by-part updates."""

    TYPE_CHOICES = (
        ('JOINT', 'Joint Closure'),
        ('SPLICE', 'Splice Enclosure'),
        ('DISTRIBUTION', 'Distribution'),
        ('TERMINATION', 'Termination'),
        ('OTHER', 'Other'),
    )

    enclosure_number = models.CharField(max_length=40, unique=True, db_index=True)
    enclosure_code = models.CharField(max_length=40, blank=True, db_index=True)
    enclosure_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='JOINT')
    pole = models.ForeignKey(
        OfcPole, on_delete=models.PROTECT, null=True, blank=True, related_name='enclosures',
        help_text='Required on capture form (pole reference).',
    )
    area = models.CharField(max_length=120, blank=True)
    road = models.CharField(max_length=120, blank=True)
    location_address = models.TextField(blank=True)
    landmark = models.CharField(max_length=255, blank=True, verbose_name='Landmark / Remarks')
    latitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=7, null=True, blank=True)
    installed_on = models.DateField(null=True, blank=True)
    installation_reason = models.CharField(max_length=255, blank=True)
    status = models.CharField(
        max_length=20, choices=AssetStatus.choices, default=AssetStatus.PARTIAL, db_index=True,
    )
    completeness = models.CharField(
        max_length=20, choices=Completeness.choices, default=Completeness.INCOMPLETE,
    )
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_enclosures_created',
    )
    modified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_enclosures_modified',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    modified_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-modified_at', 'enclosure_number']
        verbose_name = 'OFC Enclosure'
        verbose_name_plural = 'OFC Enclosures'

    def __str__(self):
        return self.enclosure_number

    def save(self, *args, **kwargs):
        if self.enclosure_number:
            self.enclosure_number = self.enclosure_number.strip().upper()
        if not self.enclosure_number:
            from ofc_network.services import next_infocl_number
            self.enclosure_number = next_infocl_number()
        self.area = (self.area or '').strip()
        self.road = (self.road or '').strip()
        self.landmark = (self.landmark or '').strip()
        self.enclosure_code = build_enclosure_code(self.enclosure_number, self.area, self.road)
        if not (self.location_address or '').strip():
            parts = [p for p in (self.area, self.road, self.landmark) if p]
            self.location_address = ', '.join(parts)
        self.completeness = self._compute_completeness()
        if self.status == AssetStatus.DRAFT and self.completeness != Completeness.INCOMPLETE:
            self.status = AssetStatus.PARTIAL
        super().save(*args, **kwargs)

    def _compute_completeness(self):
        has_loc = bool(self.area or self.road or (self.location_address or '').strip())
        has_gps = self.latitude is not None and self.longitude is not None
        has_pole = self.pole_id is not None
        has_code_inputs = bool(self.area and self.road)
        if has_pole and has_loc and has_gps and has_code_inputs:
            return Completeness.COMPLETE
        if has_pole or has_loc or has_gps:
            return Completeness.PARTIAL
        return Completeness.INCOMPLETE


class OfcAssetAttachment(models.Model):
    KIND_CHOICES = (('PHOTO', 'Photo'), ('DOCUMENT', 'Document'))
    pole = models.ForeignKey(
        OfcPole, on_delete=models.CASCADE, null=True, blank=True, related_name='attachments',
    )
    enclosure = models.ForeignKey(
        OfcEnclosure, on_delete=models.CASCADE, null=True, blank=True, related_name='attachments',
    )
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default='PHOTO')
    file = models.FileField(upload_to='ofc_network/%Y/%m/')
    caption = models.CharField(max_length=255, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_attachments_uploaded',
    )
    uploaded_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f'{self.kind} for {self.pole or self.enclosure or "—"}'


class OfcCable(models.Model):
    FIBER_COUNT_CHOICES = (
        (4, '4F'),
        (6, '6F'),
        (12, '12F'),
        (24, '24F'),
        (48, '48F'),
        (96, '96F'),
    )
    cable_number = models.CharField(max_length=40, unique=True, db_index=True)
    fiber_count = models.PositiveSmallIntegerField(choices=FIBER_COUNT_CHOICES, default=12)
    label = models.CharField(max_length=120, blank=True)
    status = models.CharField(
        max_length=20, choices=AssetStatus.choices, default=AssetStatus.ACTIVE, db_index=True,
    )
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_cables_created',
    )
    modified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_cables_modified',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    modified_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['cable_number']

    def __str__(self):
        return f'{self.cable_number} ({self.fiber_count}F)'

    def save(self, *args, **kwargs):
        if self.cable_number:
            self.cable_number = self.cable_number.strip().upper()
        if not self.cable_number:
            from ofc_network.services import next_asset_number
            self.cable_number = next_asset_number('OFC-', OfcCable, 'cable_number')
        super().save(*args, **kwargs)
        from ofc_network.services import sync_cable_cores
        sync_cable_cores(self)


class OfcFiberCore(models.Model):
    cable = models.ForeignKey(OfcCable, on_delete=models.CASCADE, related_name='cores')
    core_number = models.PositiveSmallIntegerField()
    tube_number = models.PositiveSmallIntegerField(default=1)
    colour_code = models.CharField(max_length=20)
    colour_name = models.CharField(max_length=40)

    class Meta:
        ordering = ['cable', 'core_number']
        unique_together = (('cable', 'core_number'),)

    def __str__(self):
        return self.path_label

    @property
    def display_label(self):
        return f'{self.cable.cable_number} {self.colour_name} (#{self.core_number})'

    @property
    def path_label(self):
        tube = f' T{self.tube_number}' if self.tube_number > 1 else ''
        return f'{self.cable.cable_number} {self.colour_name}{tube}'


class OfcEnclosureCable(models.Model):
    enclosure = models.ForeignKey(OfcEnclosure, on_delete=models.CASCADE, related_name='cable_presences')
    cable = models.ForeignKey(OfcCable, on_delete=models.CASCADE, related_name='enclosure_presences')
    notes = models.CharField(max_length=255, blank=True)
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_enclosure_cables_added',
    )
    added_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['cable__cable_number']
        unique_together = (('enclosure', 'cable'),)

    def __str__(self):
        return f'{self.enclosure.enclosure_number} ← {self.cable.cable_number}'


class OfcFiberSplice(models.Model):
    STATUS_CONNECTED = 'CONNECTED'
    STATUS_CAPPED = 'CAPPED'
    STATUS_RESERVED = 'RESERVED'
    STATUS_CHOICES = (
        (STATUS_CONNECTED, 'Connected'),
        (STATUS_CAPPED, 'Capped / Dead-end'),
        (STATUS_RESERVED, 'Reserved'),
    )
    CONNECT_CORE = 'CORE'
    CONNECT_MAIN = 'MAIN_LINK'
    CONNECT_CUSTOMER = 'CUSTOMER'
    CONNECTIVITY_CHOICES = (
        (CONNECT_CORE, 'Core'),
        (CONNECT_MAIN, 'Main link'),
        (CONNECT_CUSTOMER, 'Customer connectivity'),
    )

    enclosure = models.ForeignKey(OfcEnclosure, on_delete=models.CASCADE, related_name='splices')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_CONNECTED)
    connectivity_type = models.CharField(
        max_length=20, choices=CONNECTIVITY_CHOICES, default=CONNECT_CORE, db_index=True,
    )
    core_a = models.ForeignKey(OfcFiberCore, on_delete=models.CASCADE, related_name='splices_as_a')
    core_b = models.ForeignKey(
        OfcFiberCore, on_delete=models.CASCADE, null=True, blank=True, related_name='splices_as_b',
    )
    remarks = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_splices_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    modified_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['enclosure', 'core_a__cable__cable_number', 'core_a__core_number']

    def __str__(self):
        a = self.core_a.path_label if self.core_a_id else '?'
        if self.status == self.STATUS_CONNECTED and self.core_b_id:
            return f'{a} ↔ {self.core_b.path_label} [{self.get_connectivity_type_display()}]'
        return f'{a} ({self.get_status_display()})'

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.status == self.STATUS_CONNECTED and not self.core_b_id:
            raise ValidationError({'core_b': 'Select the other core for a connection.'})
        if self.status != self.STATUS_CONNECTED:
            self.core_b = None
        if self.core_a_id and self.core_b_id and self.core_a_id == self.core_b_id:
            raise ValidationError('Cannot connect a core to itself.')
        if self.core_a_id and self.core_b_id and self.core_a.cable_id == self.core_b.cable_id:
            raise ValidationError('Connect cores from two different cables.')


# Kept for existing DB tables (P2P links UI deferred — enclosure capture first).
class OfcServiceLink(models.Model):
    STATUS_CHOICES = (
        ('DRAFT', 'Draft'),
        ('ACTIVE', 'Active'),
        ('UNDER_MAINTENANCE', 'Under Maintenance'),
        ('INACTIVE', 'Inactive'),
        ('DECOMMISSIONED', 'Decommissioned'),
    )
    link_number = models.CharField(max_length=40, unique=True, db_index=True)
    client = models.ForeignKey(
        'clients.Client', on_delete=models.PROTECT, null=True, blank=True,
        related_name='ofc_service_links',
    )
    customer_name = models.CharField(max_length=200, blank=True)
    endpoint_label = models.CharField(max_length=200, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='ACTIVE', db_index=True)
    remarks = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_links_created',
    )
    modified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_links_modified',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    modified_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-modified_at']

    def __str__(self):
        return self.link_number


class OfcLinkPathNode(models.Model):
    NODE_CHOICES = (('FIBER', 'Fiber core'), ('ENCLOSURE', 'Enclosure'))
    link = models.ForeignKey(OfcServiceLink, on_delete=models.CASCADE, related_name='path_nodes')
    sequence = models.PositiveIntegerField()
    node_type = models.CharField(max_length=20, choices=NODE_CHOICES)
    fiber_core = models.ForeignKey(
        OfcFiberCore, on_delete=models.PROTECT, null=True, blank=True, related_name='link_path_nodes',
    )
    enclosure = models.ForeignKey(
        OfcEnclosure, on_delete=models.PROTECT, null=True, blank=True, related_name='link_path_nodes',
    )
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['link', 'sequence']
        unique_together = (('link', 'sequence'),)


class OfcLinkAuditEntry(models.Model):
    link = models.ForeignKey(OfcServiceLink, on_delete=models.CASCADE, related_name='audit_entries')
    action = models.CharField(max_length=40)
    detail = models.TextField(blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='ofc_link_audits',
    )
    changed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-changed_at']
