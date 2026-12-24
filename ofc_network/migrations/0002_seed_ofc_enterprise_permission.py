from django.db import migrations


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
    updates = []
    if not perm.menu_url_name:
        perm.menu_url_name = 'ofc_dashboard'
        updates.append('menu_url_name')
    if not perm.menu_icon:
        perm.menu_icon = 'bi-hdd-network'
        updates.append('menu_icon')
    if updates:
        perm.save(update_fields=updates)

    EmployeePermissionGrant = apps.get_model('accounts', 'EmployeePermissionGrant')
    Employee = apps.get_model('accounts', 'Employee')
    related_codenames = ('orders', 'scheduling', 'wcr', 'preventive_maintenance')
    employee_ids = Employee.objects.filter(
        permission_grants__is_active=True,
        permission_grants__permission__codename__in=related_codenames,
    ).distinct().values_list('pk', flat=True)
    for employee_id in employee_ids:
        EmployeePermissionGrant.objects.get_or_create(
            employee_id=employee_id,
            permission=perm,
            defaults={'is_active': True, 'notes': 'Seeded with OFC Network module'},
        )


def unseed_ofc_permission(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('ofc_network', '0001_enclosure_mobile_capture'),
        ('accounts', '0010_phase2_permission_menu_urls'),
    ]

    operations = [
        migrations.RunPython(seed_ofc_permission, unseed_ofc_permission),
    ]
