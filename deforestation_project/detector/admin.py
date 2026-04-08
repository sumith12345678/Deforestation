from django.contrib import admin
from django.utils.html import format_html
from .models import DeforestationReport


@admin.register(DeforestationReport)
class DeforestationReportAdmin(admin.ModelAdmin):

    # 👉 SHOW ALL IMPORTANT FIELDS IN LIST VIEW
    list_display = (
        "id",
        "before_image_preview",
        "after_image_preview",
        "lost_pixels",
        "total_pixels",
        "loss_percentage",
        "area_lost",
        "disasters",
        "carbon_loss",
        "created_at",
    )

    # 👉 FILTERS
    list_filter = (
        "created_at",
    )

    # 👉 SEARCH
    search_fields = (
        "explanation",
    )

    # 👉 READ ONLY FIELDS
    readonly_fields = (
        "before_image_preview",
        "after_image_preview",
        "created_at",
    )

    # 👉 FIELD ORDER IN DETAIL VIEW (ALL FIELDS)
    fields = (
        "before_image",
        "before_image_preview",
        "after_image",
        "after_image_preview",
        "lost_pixels",
        "total_pixels",
        "loss_percentage",
        "area_lost",
        "carbon_loss",
        "explanation",
        "disasters",
        "created_at",
    )

    ordering = ("-created_at",)

    # ---------- IMAGE PREVIEW HELPERS ----------

    def before_image_preview(self, obj):
        if obj.before_image:
            return format_html(
                '<img src="{}" width="50" style="border:1px solid #ccc;" />',
                obj.before_image.url
            )
        return "No image"

    before_image_preview.short_description = "Before Image"

    def after_image_preview(self, obj):
        if obj.after_image:
            return format_html(
                '<img src="{}" width="50" style="border:1px solid #ccc;" />',
                obj.after_image.url
            )
        return "No image"

    after_image_preview.short_description = "After Image"
