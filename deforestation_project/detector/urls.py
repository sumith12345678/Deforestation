from django.urls import path
from . import views

urlpatterns = [

    ## User URLs

    path('',views.user_login,name="user_login"),
    path('register',views.user_register,name="user_register"),
    path('Dashboard/', views.user_home, name="user_home"),
    path('logout/', views.logout_view, name='logout'),
    path('deforestation_list/', views.deforestation_list, name='deforestation_list'),
    path('deforestation/<int:report_id>/', views.details, name='deforestation_details'),

    ## AI URLs

    path("index/", views.index, name="index"),
    path("result/", views.result, name="result"),


    ## Admin URLs

    path('admin_home',views.admin_home,name="admin_home"),
    path('all_users',views.all_users,name="all_users"),
    path('delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    path('disater_details',views.disaster_details,name="disater_details"),


    ## Navbar URL

    path('navbar/',views.navbar,name="navbar"),
    
]
