from django.urls import path
from .views.home import home
from .views.office_setting import office_setting, update_office_addon_setting
from .views.user_profile_view import (
    user_create,
    public_assistance_create,
    public_assistance_edit,
    user_list,
    user_detail,
    user_update,
    user_delete,
    )
from .views.certificate_views import certificate_update, certificate_create, certificate_edit
from .views.export_service_sheet import download_service_sheet, export_excel, download_claim_invoice_pdf
from .views.user_service_view import user_service, prev_month_plan, service_act
from .views.create_plan import create_plan
from .views.slack import slack_interactions
from .views.init_plan import init_plan
from .views.caremana import care_mana_list,care_mana_update,care_mana_delete, care_mana_create
from .views.created_service_list import created_service_list, created_service_list_api
from .views.create_kokuho_csv import create_kokuho_csv

from . import api
from .views.addon_csv import addon_csv_import

app_name = 'dashboard'
urlpatterns = [
    path('', home, name='home'),
    path('office_setting/', office_setting, name='office_setting'),
    path('office_addon_setting_api/', update_office_addon_setting, name='office_addon_setting_api'),
    path('users/', user_list, name='user_list'),
    path('users/addon_csv_import/', addon_csv_import, name='addon_csv_import'),
    path('users/caremana_create', care_mana_create, name='care_mana_create'),
    path('user/<int:cm_id>/user_create/', user_create, name='create'),
    path('user/<int:user_id>/user_certificate_create/', certificate_create, name='certificate_create'),
    path('user/<int:user_id>/certificate_update/', certificate_update, name='certificate_update'),
    path("users/<int:user_id>/certificates/<int:certificate_id>/edit/", certificate_edit, name="certificate_edit"),
    path('user/<int:user_id>/ps_create/', public_assistance_create, name='public_assistance_create'),
    path('user/<int:user_id>/ps_edit/<int:public_assistance_id>/', public_assistance_edit, name='public_assistance_edit'),
    path('user/<int:user_id>/create_sheet/', export_excel, name='create_sheet'),
    path("users/<int:user_id>/claim-invoice/pdf/", download_claim_invoice_pdf, name="download_claim_invoice_pdf"),
    path('user/<int:user_id>/export/', download_service_sheet, name='download_service_sheet'),
    path('user/<int:user_id>/detail/', user_detail, name='detail'),
    path('user/<int:user_id>/edit/', user_update, name='update'),
    path('user/<int:user_id>/delete/', user_delete, name='delete'),
    path('user/<int:user_id>/service/', user_service, name='service'),
    path('user/<int:user_id>/service_prev/', prev_month_plan, name='prevMonthPlan'),
    path('user/<int:user_id>/service_act/',service_act, name='service_act'),
    path('user/<int:user_id>/create_plan/', create_plan, name='createPlan'),
    path('created_service_list/', created_service_list, name='created_service_list'),
    path('care_managers/', care_mana_list, name='care_mana_list'),
    path('caremanagers/<int:caremanager_id>/update/', care_mana_update, name='care_mana_update'),
    path('caremanagers/<int:caremanager_id>/delete/', care_mana_delete, name='care_mana_delete'),
    path('user/init', init_plan, name='plan'),
    path('dashboard/create_kokuho_csv/', create_kokuho_csv, name='create_kokuho_csv'),
    path("slack/interactions/", slack_interactions),

# API
    path('created_service_list/api/', created_service_list_api, name='created_service_list_api'),
    path("api/plan/<int:plan_id>/update/", api.update_schedule, name="update_schedule"),
    path("api/plan/<int:user_id>/create/", api.create_plan, name="api_create_plan"),
    path("api/plan/<int:plan_id>/delete/", api.delete_plan, name="api_delete_plan"),
    path("api/users/<user_id>/summary/", api.service_summary, name="service_summary"),
    path("api/user/<user_id>/validate/", api.validate_monthly_record, name="validate_monthly_record"),
    path("api/user/service_master_preview/", api.service_master_preview, name="service_master_preview"),
    path("api/user/<int:user_id>/copy_last_month/", api.copy_last_month, name="copy_last_month"),
]
