from django.contrib import admin
from .models import (
    Tender, Airline, Supplier, Airport, Currency, 
    UnitOfMeasure, GlobalConfig, TaxTemplate, 
    VolumeRequirement, Bid, SupplierDocument
)

class SupplierDocumentInline(admin.TabularInline):
    model = SupplierDocument
    extra = 0
    fields = ('document_type', 'status', 'verified_offline', 'admin_notes', 'file', 'uploaded_at')
    readonly_fields = ('uploaded_at',)

@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ('name', 'related_user', 'contact_email', 'bidding_status', 'manual_verification_override')
    list_editable = ('manual_verification_override',)
    search_fields = ('name', 'user__username', 'user__email')
    list_filter = ('manual_verification_override',)
    inlines = [SupplierDocumentInline]
    actions = ['approve_for_bidding_offline', 'revoke_bidding_authorization']

    def related_user(self, obj):
        return obj.user.username
    related_user.short_description = 'Username'

    def contact_email(self, obj):
        return obj.user.email
    contact_email.short_description = 'Email'

    def bidding_status(self, obj):
        if obj.is_approved_to_bid():
            if obj.manual_verification_override:
                return "Approved (Admin Override / Email)"
            return "Verified & Active"
        return "Pending Review / Missing Docs"
    bidding_status.short_description = 'Bidding Status'

    @admin.action(description="Approve selected suppliers to bid (Admin Override / Email)")
    def approve_for_bidding_offline(self, request, queryset):
        count = queryset.update(manual_verification_override=True)
        self.message_user(request, f"{count} supplier(s) approved for bidding via admin override.")

    @admin.action(description="Revoke direct bidding approval for selected suppliers")
    def revoke_bidding_authorization(self, request, queryset):
        count = queryset.update(manual_verification_override=False)
        self.message_user(request, f"{count} supplier(s) direct approval revoked.")

@admin.register(SupplierDocument)
class SupplierDocumentAdmin(admin.ModelAdmin):
    list_display = ('supplier', 'document_type', 'status', 'verified_offline', 'has_file', 'admin_notes', 'uploaded_at')
    list_filter = ('status', 'document_type', 'verified_offline')
    search_fields = ('supplier__name', 'admin_notes')
    actions = ['mark_approved_offline', 'mark_rejected']

    def has_file(self, obj):
        return bool(obj.file)
    has_file.boolean = True
    has_file.short_description = 'File Attached'

    @admin.action(description="Mark selected documents as Approved (Offline/Email verification)")
    def mark_approved_offline(self, request, queryset):
        count = queryset.update(
            status='APPROVED',
            verified_offline=True,
            rejection_reason=''
        )
        self.message_user(request, f"{count} document(s) marked as Approved (Offline Verification).")

    @admin.action(description="Mark selected documents as Rejected")
    def mark_rejected(self, request, queryset):
        count = queryset.update(
            status='REJECTED',
            rejection_reason="Rejected by administrator."
        )
        self.message_user(request, f"{count} document(s) marked as Rejected.")

@admin.register(Airline)
class AirlineAdmin(admin.ModelAdmin):
    list_display = ('name', 'get_username')
    
    def get_username(self, obj):
        return obj.user.username
    get_username.short_description = 'Username'

@admin.register(Airport)
class AirportAdmin(admin.ModelAdmin):
    list_display = ('icao_code', 'iata_code', 'name', 'country')
    search_fields = ('icao_code', 'iata_code', 'name')

@admin.register(TaxTemplate)
class TaxTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'airport', 'category', 'calculation_method', 'rate', 'currency')
    list_filter = ('airport', 'category', 'calculation_method')

@admin.register(VolumeRequirement)
class VolumeRequirementAdmin(admin.ModelAdmin):
    # Updated to your preferred list_display and list_filter
    # Added volume_usg as well so you can verify the normalization math
    list_display = ('tender', 'airline', 'airport', 'volume_amount', 'uom', 'volume_usg')
    list_filter = ('tender', 'airport', 'airline')

@admin.register(Bid)
class BidAdmin(admin.ModelAdmin):
    # Updated to show the fields you requested including round_number
    list_display = ('tender', 'supplier', 'airport', 'differential_price', 'currency', 'uom', 'round_number')
    list_filter = ('tender', 'supplier', 'round_number')
    readonly_fields = ('taxes_total',)

@admin.register(Currency)
class CurrencyAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'exchange_rate_to_usd', 'symbol')

@admin.register(UnitOfMeasure)
class UnitOfMeasureAdmin(admin.ModelAdmin):
    list_display = ('code', 'conversion_to_usg')

@admin.register(Tender)
class TenderAdmin(admin.ModelAdmin):
    list_display = ('title', 'start_date', 'end_date', 'current_round')
    list_editable = ('current_round',)
    list_filter = ('current_round',)
    search_fields = ('title',)

admin.site.register(GlobalConfig)