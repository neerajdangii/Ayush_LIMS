from __future__ import annotations

from pathlib import Path
import shutil
import tempfile

from django.conf import settings
from django.core.files import File
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone
from django.utils.html import escape

from bookings.models import Booking, CustomerMaster, ProtocolMaster, SampleNameMaster, TestMaster
from .template_library import build_tests_without_templates_table
from .dependencies import DependencyUnavailable, run_document_conversion


class ReportRemark(models.Model):
    serial_no = models.CharField(max_length=4, unique=True, null=True, blank=True, editable=False)
    title = models.CharField(max_length=255)
    content = models.TextField()
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "title"]

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.serial_no:
            last = type(self).objects.exclude(serial_no__isnull=True).order_by("-serial_no").first()
            self.serial_no = f"{(int(last.serial_no) if last else 0) + 1:04d}"
        super().save(*args, **kwargs)


class ReportTemplate(models.Model):
    serial_no = models.CharField(max_length=4, unique=True, null=True, blank=True, editable=False)
    name = models.CharField(max_length=255, unique=True)
    sample_name = models.ForeignKey(
        SampleNameMaster,
        on_delete=models.SET_NULL,
        related_name="report_templates",
        null=True,
        blank=True,
    )
    protocol = models.ForeignKey(
        ProtocolMaster,
        on_delete=models.SET_NULL,
        related_name="report_templates",
        null=True,
        blank=True,
    )
    description = models.CharField(max_length=255, blank=True)
    content = models.TextField()
    is_active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.serial_no:
            last = type(self).objects.exclude(serial_no__isnull=True).order_by("-serial_no").first()
            self.serial_no = f"{(int(last.serial_no) if last else 0) + 1:04d}"
        super().save(*args, **kwargs)
        if self.is_default:
            self.__class__.objects.exclude(pk=self.pk).filter(is_default=True).update(is_default=False)


class COALetterhead(models.Model):
    class LayoutMode(models.TextChoices):
        DEFAULT = "default", "Use current default"
        FULL = "full", "Full page image"
        PARTS = "parts", "Header / Middle / Footer"

    name = models.CharField(max_length=120, default="COA Letterhead")
    layout_mode = models.CharField(max_length=20, choices=LayoutMode.choices, default=LayoutMode.DEFAULT)
    full_image = models.FileField(upload_to="coa_letterheads/", null=True, blank=True)
    header_image = models.FileField(upload_to="coa_letterheads/", null=True, blank=True)
    middle_image = models.FileField(upload_to="coa_letterheads/", null=True, blank=True)
    footer_image = models.FileField(upload_to="coa_letterheads/", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    show_report_title = models.BooleanField(default=True)
    report_title = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "COA Letterhead"
        verbose_name_plural = "COA Letterhead"
        permissions = [
            ("manage_letterheads", "Can upload and manage COA and Test letterheads"),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_active(cls):
        letterhead = cls.objects.filter(pk=1, is_active=True).first()
        if not letterhead or letterhead.layout_mode == cls.LayoutMode.DEFAULT:
            return None
        if letterhead.layout_mode == cls.LayoutMode.FULL and not letterhead.has_full_image:
            return None
        if letterhead.layout_mode == cls.LayoutMode.PARTS and not letterhead.has_part_images:
            return None
        return letterhead

    @property
    def has_full_image(self):
        return bool(self.full_image)

    @property
    def has_part_images(self):
        return bool(self.header_image or self.middle_image or self.footer_image)


class TestLetterhead(models.Model):
    """Singleton letterhead used only for Test Report documents."""

    class LayoutMode(models.TextChoices):
        DEFAULT = "default", "Use current default"
        FULL = "full", "Full page image"
        PARTS = "parts", "Header / Middle / Footer"

    name = models.CharField(max_length=120, default="Test Letterhead")
    layout_mode = models.CharField(max_length=20, choices=LayoutMode.choices, default=LayoutMode.DEFAULT)
    full_image = models.FileField(upload_to="test_letterheads/", null=True, blank=True)
    header_image = models.FileField(upload_to="test_letterheads/", null=True, blank=True)
    middle_image = models.FileField(upload_to="test_letterheads/", null=True, blank=True)
    footer_image = models.FileField(upload_to="test_letterheads/", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    show_report_title = models.BooleanField(default=True)
    report_title = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Test Letterhead"
        verbose_name_plural = "Test Letterhead"

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_active(cls):
        letterhead = cls.objects.filter(pk=1, is_active=True).first()
        if not letterhead or letterhead.layout_mode == cls.LayoutMode.DEFAULT:
            return None
        if letterhead.layout_mode == cls.LayoutMode.FULL and not letterhead.has_full_image:
            return None
        if letterhead.layout_mode == cls.LayoutMode.PARTS and not letterhead.has_part_images:
            return None
        return letterhead

    @property
    def has_full_image(self):
        return bool(self.full_image)

    @property
    def has_part_images(self):
        return bool(self.header_image or self.middle_image or self.footer_image)


class ReportVerificationPortal(models.Model):
    """Singleton presentation settings for public report QR verification pages."""

    color_validator = RegexValidator(
        regex=r"^#[0-9A-Fa-f]{6}$",
        message="Enter a six-digit hex color such as #1473E6.",
    )

    verification_page_enabled = models.BooleanField(default=True)
    public_report_enabled = models.BooleanField(default=True)
    title = models.CharField(max_length=180, default="Test Certificate Authenticity Portal")
    verified_label = models.CharField(max_length=40, default="VERIFIED")
    order_label = models.CharField(max_length=80, default="Order No")
    report_label = models.CharField(max_length=80, default="Report No")
    customer_label = models.CharField(max_length=80, default="Customer Name")
    sample_label = models.CharField(max_length=80, default="Sample Desc")
    layout_html = models.TextField(
        blank=True,
        help_text="Optional custom layout. Use the listed placeholders for report data.",
    )
    portal_logo = models.ImageField(upload_to="report_verification_portal/", blank=True, null=True)
    instruction = models.TextField(
        default="To verify the authenticity of your test certificate, please match the above information with the information printed on your test certificate."
    )
    view_report_label = models.CharField(max_length=60, default="View Report")
    page_background_color = models.CharField(max_length=7, default="#F1F4F8", validators=[color_validator])
    panel_background_color = models.CharField(max_length=7, default="#FFFFFF", validators=[color_validator])
    title_background_color = models.CharField(max_length=7, default="#8DE98F", validators=[color_validator])
    accent_color = models.CharField(max_length=7, default="#B51E24", validators=[color_validator])
    button_color = models.CharField(max_length=7, default="#1673E8", validators=[color_validator])
    button_text_color = models.CharField(max_length=7, default="#FFFFFF", validators=[color_validator])
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Report QR Verification Portal"
        verbose_name_plural = "Report QR Verification Portal"
        default_permissions = ()

    def __str__(self):
        return "Report QR Verification Portal"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        return cls.objects.filter(pk=1).first() or cls(pk=1)


class TDSDocumentTemplate(models.Model):
    serial_no = models.CharField(max_length=4, unique=True, null=True, blank=True, editable=False)
    class DocumentType(models.TextChoices):
        CS = "cs", "CS"
        ADS = "ads", "ADS"
        AC = "ac", "AC"
        CHECKLIST = "checklist", "Checklist"
        TRF = "trf", "TRF"
        JOB_ORDER = "job_order", "Print Job Order"

    class DisplayMode(models.TextChoices):
        EDITABLE = "editable", "Editable content"
        SOURCE_FILE = "source_file", "Display uploaded file"

    document_type = models.CharField(max_length=20, choices=DocumentType.choices)
    name = models.CharField(max_length=255)
    test = models.ForeignKey(
        TestMaster,
        on_delete=models.SET_NULL,
        related_name="tds_document_templates",
        null=True,
        blank=True,
        help_text="Use this for ADS test-wise templates.",
    )
    customer = models.ForeignKey(
        CustomerMaster,
        on_delete=models.SET_NULL,
        related_name="tds_document_templates",
        null=True,
        blank=True,
        help_text="For ADS only. Leave blank to make this master available to all parties.",
    )
    sample_name = models.ForeignKey(
        SampleNameMaster,
        on_delete=models.SET_NULL,
        related_name="tds_document_templates",
        null=True,
        blank=True,
        help_text="For ADS only. Leave blank to make this master available for all products.",
    )
    description = models.CharField(max_length=255, blank=True)
    display_mode = models.CharField(max_length=20, choices=DisplayMode.choices, default=DisplayMode.EDITABLE)
    header_content = models.TextField(blank=True)
    content = models.TextField(blank=True)
    footer_content = models.TextField(blank=True)
    source_file = models.FileField(upload_to="tds_templates/", null=True, blank=True)
    source_preview_file = models.FileField(upload_to="tds_template_previews/", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["document_type", "test__name", "name"]
        unique_together = ("document_type", "name", "test", "customer", "sample_name")

    def __str__(self) -> str:
        test_name = f" - {self.test.name}" if self.test_id else ""
        return f"{self.get_document_type_display()}{test_name}: {self.name}"

    def save(self, *args, **kwargs):
        if not self.serial_no:
            last = type(self).objects.exclude(serial_no__isnull=True).order_by("-serial_no").first()
            self.serial_no = f"{(int(last.serial_no) if last else 0) + 1:04d}"
        super().save(*args, **kwargs)

    def generate_source_preview(self):
        if not self.source_file:
            return False, "No source file uploaded."

        suffix = Path(self.source_file.name or "").suffix.lower()
        if suffix == ".pdf":
            return True, "PDF source file will be displayed directly."
        if suffix not in {".doc", ".docx"}:
            return True, "This source file type does not need PDF conversion."

        converter = shutil.which("libreoffice") or shutil.which("soffice")
        if not converter:
            return False, "LibreOffice is not installed, so Word preview PDF could not be generated."

        with tempfile.TemporaryDirectory() as tmp_dir:
            input_path = Path(tmp_dir) / f"source{suffix}"
            output_path = Path(tmp_dir) / "source.pdf"

            self.source_file.open("rb")
            try:
                input_path.write_bytes(self.source_file.read())
            finally:
                self.source_file.close()

            try:
                result = run_document_conversion(
                    [
                        converter,
                        "--headless",
                        "--convert-to",
                        "pdf",
                        "--outdir",
                        tmp_dir,
                        str(input_path),
                    ]
                )
            except DependencyUnavailable as exc:
                return False, str(exc)
            if result.returncode != 0 or not output_path.exists():
                detail = (result.stderr or result.stdout or b"").decode("utf-8", errors="ignore").strip()
                return False, detail or "Word preview PDF could not be generated."

            preview_name = f"{Path(self.source_file.name).stem}.pdf"
            with output_path.open("rb") as preview:
                self.source_preview_file.save(preview_name, File(preview), save=False)
        return True, "Word file converted to PDF preview."


class Report(models.Model):

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        MANAGER_APPROVED = "manager_approved", "Approved by Manager"
        INCHARGE_APPROVED = "incharge_approved", "Approved by Incharge"

    class FinalOutcome(models.TextChoices):
        DRAFT = "draft", "Draft"
        PASS = "pass", "Pass"

    booking = models.OneToOneField(
        Booking,
        on_delete=models.CASCADE,
        related_name="report"
    )

    analysis_end_date = models.DateTimeField(null=True, blank=True)
    show_qr_code = models.BooleanField(default=True)
    report_template = models.ForeignKey(
        ReportTemplate,
        on_delete=models.SET_NULL,
        related_name="reports",
        null=True,
        blank=True,
    )

    manager = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="managed_reports",
        null=True,
        blank=True,
    )

    manager_name = models.CharField(max_length=255, blank=True)
    manager_signature = models.CharField(max_length=255, blank=True)

    incharge = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="incharge_reports",
        null=True,
        blank=True,
    )

    incharge_name = models.CharField(max_length=255, blank=True)
    incharge_signature = models.CharField(max_length=255, blank=True)

    status = models.CharField(
        max_length=30,
        choices=Status.choices,
        default=Status.DRAFT
    )

    ceo_content = models.TextField(blank=True)
    final_outcome = models.CharField(
        max_length=10,
        choices=FinalOutcome.choices,
        default=FinalOutcome.DRAFT,
    )
    selected_remark = models.ForeignKey(
        ReportRemark,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reports",
    )
    remark_text = models.TextField(blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="reports",
        null=True,
        blank=True,
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="updated_reports",
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        permissions = [("view_report_data_sheet", "Can view Report Data Sheet")]

    @property
    def certificate_no(self) -> str:
        booking = self.booking

        if not booking:
            return "-"
        return booking.certificate_no

    @property
    def test_names(self) -> str:
        return ", ".join(
            self.booking.test_to_be_performed.values_list("name", flat=True)
        )

    @property
    def tests_with_templates(self):
        """Return tests that have assigned report templates (e.g., Assay)."""
        return self.booking.test_to_be_performed.select_related("report_template").filter(
            report_template__isnull=False,
            report_template__is_active=True,
        ).order_by("name")

    @property
    def tests_without_templates(self):
        """Return tests that don't have assigned report templates."""
        return self.booking.test_to_be_performed.select_related("report_template").filter(
            report_template__isnull=True,
        ).order_by("name")

    @property
    def generic_tests_table_html(self):
        """Generate HTML table for tests without custom templates."""
        tests_without = self.tests_without_templates
        if not tests_without.exists():
            return ""
        return build_tests_without_templates_table(tests_without)

    def approve_by_manager(self, manager_user, incharge_user=None):
        self.manager = manager_user
        self.manager_name = manager_user.get_full_name() or manager_user.username
        self.updated_by = manager_user
        signature_url = None
        profile = getattr(manager_user, "profile", None)
        if profile and getattr(profile, "signature_file", None):
            try:
                signature_url = profile.signature_file.url
            except Exception:
                signature_url = None
        if signature_url:
            self.manager_signature = f'<img src="{escape(signature_url)}" alt="Checked by signature">'
        else:
            self.manager_signature = "Digitally Signed"

        self.incharge = incharge_user

        if incharge_user:
            self.incharge_name = (
                incharge_user.get_full_name() or incharge_user.username
            )
            incharge_sig_url = None
            profile = getattr(incharge_user, "profile", None)
            if profile and getattr(profile, "signature_file", None):
                try:
                    incharge_sig_url = profile.signature_file.url
                except Exception:
                    incharge_sig_url = None
            if incharge_sig_url:
                self.incharge_signature = f'<img src="{escape(incharge_sig_url)}" alt="Incharge signature">'
            else:
                self.incharge_signature = "Digital Sign"
            self.status = self.Status.INCHARGE_APPROVED
        else:
            self.incharge_name = ""
            self.incharge_signature = ""
            self.status = self.Status.MANAGER_APPROVED

        self.save(
            update_fields=[
                "manager",
                "manager_name",
                "manager_signature",
                "incharge",
                "incharge_name",
                "incharge_signature",
                "status",
                "updated_by",
                "updated_at",
            ]
        )

    @property
    def updated_by_display(self) -> str:
        actor = self.updated_by or self.manager or self.created_by
        if not actor:
            return "-"
        return actor.get_full_name() or actor.username

    def __str__(self) -> str:
        reg = self.booking.sample_registration_no if self.booking else None
        return f"Report - {reg or 'No Reg No'}"


class ReportRelease(models.Model):
    class Channel(models.TextChoices):
        WHATSAPP = "whatsapp", "WhatsApp"
        EMAIL = "email", "Email"

    report = models.ForeignKey(
        Report,
        on_delete=models.SET_NULL,
        related_name="release_records",
        null=True,
        blank=True,
    )
    certificate_no = models.CharField(max_length=120, blank=True)
    sample_registration_no = models.CharField(max_length=120, blank=True)
    batch_no = models.CharField(max_length=120, blank=True)
    booking_code = models.CharField(max_length=120, blank=True)
    sample_name = models.CharField(max_length=255, blank=True)
    party_name = models.CharField(max_length=255, blank=True)
    contact = models.CharField(max_length=255, blank=True)
    report_url = models.URLField(max_length=1000, blank=True)
    channel = models.CharField(max_length=20, choices=Channel.choices)
    released_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="report_release_records",
        null=True,
        blank=True,
    )
    released_by_name = models.CharField(max_length=255, blank=True)
    # Snapshot of the COA analysis-completion date when the report is released.
    # ``released_at`` remains the timestamp at which the user sends the report.
    release_date = models.DateTimeField(null=True, blank=True)
    coa_created_at = models.DateTimeField(null=True, blank=True)
    released_at = models.DateTimeField(default=timezone.now, db_index=True)
    previous_release_date = models.DateTimeField(null=True, blank=True)
    previous_coa_created_at = models.DateTimeField(null=True, blank=True)
    previous_released_at = models.DateTimeField(null=True, blank=True)
    has_changes = models.BooleanField(default=False)

    class Meta:
        ordering = ["-released_at", "-pk"]

    @property
    def analysis_end_date_changed(self):
        """Whether a re-release used a different COA analysis end date."""
        if not self.has_changes or not self.previous_release_date or not self.release_date:
            return False
        previous_date = (
            timezone.localtime(self.previous_release_date).date()
            if timezone.is_aware(self.previous_release_date)
            else self.previous_release_date.date()
        )
        current_date = (
            timezone.localtime(self.release_date).date()
            if timezone.is_aware(self.release_date)
            else self.release_date.date()
        )
        return previous_date != current_date

    def __str__(self) -> str:
        return f"{self.certificate_no or self.sample_registration_no} via {self.get_channel_display()}"
