from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from config.version import PRODUCT_NAME, SHORT_NAME

admin.site.site_header = PRODUCT_NAME
admin.site.site_title = f'{SHORT_NAME} Admin'
admin.site.index_title = 'Administration'

urlpatterns = [
    path('', include('accounts.urls')),
    path('admin/', admin.site.urls),
    path('dashboard/', include('dashboard.urls')),
    path('enquiries/', include('enquiries.urls')),
    path('estimate-boq/', include('estimate_boq.urls')),
    path('orders/', include('voice_assistant.urls')),
    path('orders/', include('orders.urls')),
    path('clients/', include('clients.urls')),
    path('wcr/', include('wcr.urls')),
    path('billing/', include('billing.urls')),
    path('boq/', include('boq.urls')),
    path('quotations/', include('quotations.urls')),
    path('attendance/', include('attendance.urls')),
    path('document-generator/', include('document_generator.urls')),
    path('company-settings/', include('company_settings.urls')),
    path('scheduling/', include('scheduling.urls')),
    path('productivity/', include('productivity.urls')),
    path('case-intelligence/', include('case_intelligence.urls')),
    path('daily-meetings/', include('daily_meetings.urls')),
    path('requests/', include('employee_requests.urls')),
    path('special-projects/', include('special_projects.urls')),
    path('fleet/', include('fleet.urls')),
    path('project-expenses/', include('project_expenses.urls')),
    path('preventive-maintenance/', include('preventive_maintenance.urls')),
    path('tasks/', include('task_manager.urls')),
    path('ofc-network/', include('ofc_network.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler403 = 'accounts.error_handlers.permission_denied_view'
handler404 = 'accounts.error_handlers.page_not_found_view'
handler500 = 'accounts.error_handlers.server_error_view'
