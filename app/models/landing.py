from datetime import datetime
from app import db


class LandingPage(db.Model):
    __tablename__ = 'landing_page'

    id = db.Column(db.Integer, primary_key=True)

    # Hero and branding
    hero_title = db.Column(db.String(255), nullable=True)
    hero_subtitle = db.Column(db.Text, nullable=True)
    hero_image_path = db.Column(db.String(512), nullable=True)
    school_logo_path = db.Column(db.String(512), nullable=True)

    # CTAs
    cta_register_text = db.Column(db.String(120), nullable=True)
    cta_register_link = db.Column(db.String(512), nullable=True)
    cta_results_text = db.Column(db.String(120), nullable=True)
    cta_results_link = db.Column(db.String(512), nullable=True)

    # Theme (CSS variables)
    theme_primary_color = db.Column(db.String(20), nullable=True)
    theme_secondary_color = db.Column(db.String(20), nullable=True)
    theme_accent_color = db.Column(db.String(20), nullable=True)
    theme_bg_color = db.Column(db.String(20), nullable=True)

    # Sections toggles
    show_activities = db.Column(db.Boolean, default=True, nullable=False)
    show_timetables = db.Column(db.Boolean, default=True, nullable=False)
    show_exam_schedules = db.Column(db.Boolean, default=True, nullable=False)
    show_about = db.Column(db.Boolean, default=True, nullable=False)
    show_staff = db.Column(db.Boolean, default=True, nullable=False)
    show_quick_ctas = db.Column(db.Boolean, default=True, nullable=False)
    show_gallery = db.Column(db.Boolean, default=False, nullable=False)
    show_bank_footer = db.Column(db.Boolean, default=False, nullable=False)
    show_services = db.Column(db.Boolean, default=True, nullable=False)
    show_levels = db.Column(db.Boolean, default=True, nullable=False)

    # Links for timetables by stage
    timetable_basic_link = db.Column(db.String(512), nullable=True)
    timetable_middle_link = db.Column(db.String(512), nullable=True)
    timetable_high_link = db.Column(db.String(512), nullable=True)

    # Links for exam schedules by stage
    exam_basic_link = db.Column(db.String(512), nullable=True)
    exam_middle_link = db.Column(db.String(512), nullable=True)
    exam_high_link = db.Column(db.String(512), nullable=True)

    # About section
    about_text = db.Column(db.Text, nullable=True)
    about_image_path = db.Column(db.String(512), nullable=True)
    about_youtube_url = db.Column(db.String(512), nullable=True)

    # Optional contact map embed
    contact_map_embed = db.Column(db.Text, nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class LandingService(db.Model):
    __tablename__ = 'landing_service'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    body_text = db.Column(db.Text, nullable=True)
    icon_class = db.Column(db.String(100), nullable=True)  # e.g., 'fas fa-book'
    image_path = db.Column(db.String(512), nullable=True)
    link_url = db.Column(db.String(512), nullable=True)
    order_index = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class LandingLevel(db.Model):
    __tablename__ = 'landing_level'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    body_text = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(512), nullable=True)
    link_url = db.Column(db.String(512), nullable=True)
    order_index = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class LandingExamCard(db.Model):
    __tablename__ = 'landing_exam_card'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(512), nullable=True)  # snapshot image of the schedule
    stage = db.Column(db.String(50), nullable=True)  # basic | middle | high
    link_url = db.Column(db.String(512), nullable=True)  # link to detailed page/file
    card_type = db.Column(db.String(30), nullable=False, default='exam')  # exam | test
    order_index = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

class LandingGallery(db.Model):
    __tablename__ = 'landing_gallery'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=True)
    image_path = db.Column(db.String(512), nullable=True)
    youtube_url = db.Column(db.String(512), nullable=True)
    order_index = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class LandingActivity(db.Model):
    __tablename__ = 'landing_activity'

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    body_text = db.Column(db.Text, nullable=True)
    image_path = db.Column(db.String(512), nullable=True)
    youtube_url = db.Column(db.String(512), nullable=True)  # YouTube link only
    # category: activity | conference | initiative (free-text with suggested values)
    category = db.Column(db.String(50), nullable=True)
    order_index = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class LandingStaff(db.Model):
    __tablename__ = 'landing_staff'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    role_title = db.Column(db.String(255), nullable=True)
    bio = db.Column(db.Text, nullable=True)
    photo_path = db.Column(db.String(512), nullable=True)
    order_index = db.Column(db.Integer, default=0, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
