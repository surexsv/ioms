"""
Recover OFC after source loss: restore Django state + add mobile capture columns.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def seed_ofc_permission(apps, schema_editor):
    ModulePermission = apps.get_model('accounts', 'ModulePermission')
    perm, _ = ModulePermission.objects.get_or_create(
        codename='ofc_network',
        defaults={
            'name': 'OFC Network',
            'category': 'operations',
            'menu_url_name': 'ofc_dashboard',
            'menu_icon': 'bi-hdd-network',
            'sort_order': 46,
            'is_active': True,
            'is_system': True,
        },
    )
    ModulePermission.objects.filter(codename='ofc_network').update(
        name='OFC Network',
        menu_url_name='ofc_dashboard',
        menu_icon='bi-hdd-network',
        is_active=True,
    )
    EmployeePermissionGrant = apps.get_model('accounts', 'EmployeePermissionGrant')
    Employee = apps.get_model('accounts', 'Employee')
    employee_ids = Employee.objects.filter(
        permission_grants__is_active=True,
        permission_grants__permission__codename__in=('orders', 'scheduling', 'wcr'),
    ).distinct().values_list('pk', flat=True)
    for employee_id in employee_ids:
        EmployeePermissionGrant.objects.get_or_create(
            employee_id=employee_id,
            permission_id=perm.pk,
            defaults={'is_active': True, 'notes': 'Seeded with OFC Network module'},
        )


def unseed_ofc_permission(apps, schema_editor):
    pass


def _table_names(connection):
    return set(connection.introspection.table_names())


def _column_names(connection, table_name):
    with connection.cursor() as cursor:
        return {
            col.name
            for col in connection.introspection.get_table_description(cursor, table_name)
        }


def add_capture_columns(apps, schema_editor):
    connection = schema_editor.connection
    tables = _table_names(connection)
    has_enc = 'ofc_network_ofcenclosure' in tables

    if not has_enc:
        from ofc_network import models as ofc_models
        for model in (
            ofc_models.OfcPole,
            ofc_models.OfcEnclosure,
            ofc_models.OfcCable,
            ofc_models.OfcFiberCore,
            ofc_models.OfcEnclosureCable,
            ofc_models.OfcFiberSplice,
            ofc_models.OfcAssetAttachment,
            ofc_models.OfcServiceLink,
            ofc_models.OfcLinkPathNode,
            ofc_models.OfcLinkAuditEntry,
        ):
            schema_editor.create_model(model)
        return

    existing = _column_names(connection, 'ofc_network_ofcenclosure')
    alters = []
    if 'enclosure_code' not in existing:
        alters.append(
            "ALTER TABLE ofc_network_ofcenclosure "
            "ADD COLUMN enclosure_code varchar(40) NOT NULL DEFAULT ''"
        )
    if 'area' not in existing:
        alters.append(
            "ALTER TABLE ofc_network_ofcenclosure "
            "ADD COLUMN area varchar(120) NOT NULL DEFAULT ''"
        )
    if 'road' not in existing:
        alters.append(
            "ALTER TABLE ofc_network_ofcenclosure "
            "ADD COLUMN road varchar(120) NOT NULL DEFAULT ''"
        )
    if 'landmark' not in existing:
        alters.append(
            "ALTER TABLE ofc_network_ofcenclosure "
            "ADD COLUMN landmark varchar(255) NOT NULL DEFAULT ''"
        )
    with connection.cursor() as cursor:
        for sql in alters:
            cursor.execute(sql)

        if 'ofc_network_ofcfibersplice' in tables:
            splice_cols = _column_names(connection, 'ofc_network_ofcfibersplice')
            if 'connectivity_type' not in splice_cols:
                cursor.execute(
                    "ALTER TABLE ofc_network_ofcfibersplice "
                    "ADD COLUMN connectivity_type varchar(20) NOT NULL DEFAULT 'CORE'"
                )


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('clients', '0005_alter_client_gst_type'),
        ('accounts', '0010_phase2_permission_menu_urls'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='OfcPole',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('pole_number', models.CharField(db_index=True, max_length=40, unique=True)),
                        ('location_address', models.TextField(blank=True)),
                        ('latitude', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                        ('longitude', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                        ('pole_type', models.CharField(default='ELECTRICAL', max_length=20)),
                        ('ownership', models.CharField(blank=True, default='KSEB', max_length=20)),
                        ('installed_on', models.DateField(blank=True, null=True)),
                        ('status', models.CharField(db_index=True, default='ACTIVE', max_length=20)),
                        ('completeness', models.CharField(default='PARTIAL', max_length=20)),
                        ('remarks', models.TextField(blank=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('modified_at', models.DateTimeField(auto_now=True)),
                        ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_poles_created', to=settings.AUTH_USER_MODEL)),
                        ('modified_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_poles_modified', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'ordering': ['pole_number']},
                ),
                migrations.CreateModel(
                    name='OfcEnclosure',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('enclosure_number', models.CharField(db_index=True, max_length=40, unique=True)),
                        ('enclosure_code', models.CharField(blank=True, db_index=True, max_length=40)),
                        ('enclosure_type', models.CharField(default='JOINT', max_length=20)),
                        ('area', models.CharField(blank=True, max_length=120)),
                        ('road', models.CharField(blank=True, max_length=120)),
                        ('location_address', models.TextField(blank=True)),
                        ('landmark', models.CharField(blank=True, max_length=255, verbose_name='Landmark / Remarks')),
                        ('latitude', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                        ('longitude', models.DecimalField(blank=True, decimal_places=7, max_digits=10, null=True)),
                        ('installed_on', models.DateField(blank=True, null=True)),
                        ('installation_reason', models.CharField(blank=True, max_length=255)),
                        ('status', models.CharField(db_index=True, default='PARTIAL', max_length=20)),
                        ('completeness', models.CharField(default='INCOMPLETE', max_length=20)),
                        ('remarks', models.TextField(blank=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('modified_at', models.DateTimeField(auto_now=True)),
                        ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_enclosures_created', to=settings.AUTH_USER_MODEL)),
                        ('modified_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_enclosures_modified', to=settings.AUTH_USER_MODEL)),
                        ('pole', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='enclosures', to='ofc_network.ofcpole')),
                    ],
                    options={'ordering': ['-modified_at', 'enclosure_number']},
                ),
                migrations.CreateModel(
                    name='OfcCable',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('cable_number', models.CharField(db_index=True, max_length=40, unique=True)),
                        ('fiber_count', models.PositiveSmallIntegerField(default=12)),
                        ('label', models.CharField(blank=True, max_length=120)),
                        ('status', models.CharField(db_index=True, default='ACTIVE', max_length=20)),
                        ('remarks', models.TextField(blank=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('modified_at', models.DateTimeField(auto_now=True)),
                        ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_cables_created', to=settings.AUTH_USER_MODEL)),
                        ('modified_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_cables_modified', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'ordering': ['cable_number']},
                ),
                migrations.CreateModel(
                    name='OfcFiberCore',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('core_number', models.PositiveSmallIntegerField()),
                        ('tube_number', models.PositiveSmallIntegerField(default=1)),
                        ('colour_code', models.CharField(max_length=20)),
                        ('colour_name', models.CharField(max_length=40)),
                        ('cable', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='cores', to='ofc_network.ofccable')),
                    ],
                    options={'ordering': ['cable', 'core_number'], 'unique_together': {('cable', 'core_number')}},
                ),
                migrations.CreateModel(
                    name='OfcEnclosureCable',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('notes', models.CharField(blank=True, max_length=255)),
                        ('added_at', models.DateTimeField()),
                        ('added_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_enclosure_cables_added', to=settings.AUTH_USER_MODEL)),
                        ('cable', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='enclosure_presences', to='ofc_network.ofccable')),
                        ('enclosure', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='cable_presences', to='ofc_network.ofcenclosure')),
                    ],
                    options={'ordering': ['cable__cable_number'], 'unique_together': {('enclosure', 'cable')}},
                ),
                migrations.CreateModel(
                    name='OfcFiberSplice',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('status', models.CharField(default='CONNECTED', max_length=20)),
                        ('connectivity_type', models.CharField(db_index=True, default='CORE', max_length=20)),
                        ('remarks', models.CharField(blank=True, max_length=255)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('modified_at', models.DateTimeField(auto_now=True)),
                        ('core_a', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='splices_as_a', to='ofc_network.ofcfibercore')),
                        ('core_b', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='splices_as_b', to='ofc_network.ofcfibercore')),
                        ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_splices_created', to=settings.AUTH_USER_MODEL)),
                        ('enclosure', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='splices', to='ofc_network.ofcenclosure')),
                    ],
                    options={'ordering': ['enclosure', 'core_a__cable__cable_number', 'core_a__core_number']},
                ),
                migrations.CreateModel(
                    name='OfcAssetAttachment',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('kind', models.CharField(default='PHOTO', max_length=20)),
                        ('file', models.FileField(upload_to='ofc_network/%Y/%m/')),
                        ('caption', models.CharField(blank=True, max_length=255)),
                        ('uploaded_at', models.DateTimeField()),
                        ('enclosure', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='attachments', to='ofc_network.ofcenclosure')),
                        ('pole', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='attachments', to='ofc_network.ofcpole')),
                        ('uploaded_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_attachments_uploaded', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'ordering': ['-uploaded_at']},
                ),
                migrations.CreateModel(
                    name='OfcServiceLink',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('link_number', models.CharField(db_index=True, max_length=40, unique=True)),
                        ('customer_name', models.CharField(blank=True, max_length=200)),
                        ('endpoint_label', models.CharField(blank=True, max_length=200)),
                        ('status', models.CharField(db_index=True, default='ACTIVE', max_length=20)),
                        ('remarks', models.TextField(blank=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('modified_at', models.DateTimeField(auto_now=True)),
                        ('client', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='ofc_service_links', to='clients.client')),
                        ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_links_created', to=settings.AUTH_USER_MODEL)),
                        ('modified_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_links_modified', to=settings.AUTH_USER_MODEL)),
                    ],
                    options={'ordering': ['-modified_at']},
                ),
                migrations.CreateModel(
                    name='OfcLinkPathNode',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('sequence', models.PositiveIntegerField()),
                        ('node_type', models.CharField(max_length=20)),
                        ('notes', models.CharField(blank=True, max_length=255)),
                        ('enclosure', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='link_path_nodes', to='ofc_network.ofcenclosure')),
                        ('fiber_core', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='link_path_nodes', to='ofc_network.ofcfibercore')),
                        ('link', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='path_nodes', to='ofc_network.ofcservicelink')),
                    ],
                    options={'ordering': ['link', 'sequence'], 'unique_together': {('link', 'sequence')}},
                ),
                migrations.CreateModel(
                    name='OfcLinkAuditEntry',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('action', models.CharField(max_length=40)),
                        ('detail', models.TextField(blank=True)),
                        ('changed_at', models.DateTimeField()),
                        ('changed_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='ofc_link_audits', to=settings.AUTH_USER_MODEL)),
                        ('link', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='audit_entries', to='ofc_network.ofcservicelink')),
                    ],
                    options={'ordering': ['-changed_at']},
                ),
            ],
            database_operations=[],
        ),
        migrations.RunPython(add_capture_columns, noop_reverse),
        migrations.RunPython(seed_ofc_permission, unseed_ofc_permission),
    ]
