from flask import Flask, render_template, redirect, url_for, flash
from flask_bootstrap import Bootstrap5
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import String, Text, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from flask_wtf import FlaskForm
from wtforms import StringField, SubmitField, TextAreaField, EmailField, PasswordField
from wtforms.validators import DataRequired, Email, Length
from flask_ckeditor import CKEditor, CKEditorField
from werkzeug.security import generate_password_hash, check_password_hash
from flask_migrate import Migrate
from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    UserMixin,
    login_required,
    current_user,
)
from functools import wraps
import nh3

app = Flask(__name__)
Bootstrap5(app)
CKEditor(app)
login_manager = LoginManager()
login_manager.init_app(app)


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///posts.db"
# app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///blog.db"
app.config["SECRET_KEY"] = "mysecretkey007"
db.init_app(app)
migrate = Migrate(app, db)


class User(db.Model, UserMixin):
    id: Mapped[int] = mapped_column(primary_key=True, unique=True)
    email: Mapped[str] = mapped_column(String(250), unique=True)
    password: Mapped[str] = mapped_column(String(250))
    username: Mapped[str] = mapped_column(String(250))
    posts: Mapped[list["Posts"]] = relationship(back_populates="user")
    comments: Mapped[list["Comments"]] = relationship(back_populates="user")


class Posts(db.Model):
    id: Mapped[int] = mapped_column(primary_key=True, unique=True)
    title: Mapped[str] = mapped_column(String(250), unique=True)
    subtitle: Mapped[str] = mapped_column(String(250))
    user_name: Mapped[str] = mapped_column(String(250))
    img_url: Mapped[str] = mapped_column(String(250))
    content: Mapped[str] = mapped_column(Text)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("user.id", name="fk_user_id")
    )
    user: Mapped["User"] = relationship(back_populates="posts")
    comments: Mapped["Comments"] = relationship(back_populates="posts")


class Comments(db.Model):
    id: Mapped[int] = mapped_column(primary_key=True, unique=True)
    text: Mapped[str] = mapped_column(Text)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("user.id", name="fk_user_id")
    )
    user: Mapped["User"] = relationship(back_populates="comments")
    post_id: Mapped[int | None] = mapped_column(
        ForeignKey("posts.id", name="fk_post_id")
    )
    posts: Mapped[list["Posts"]] = relationship(back_populates="comments")


with app.app_context():
    db.create_all()


class BlogForm(FlaskForm):
    title = StringField("Blog Post Title", validators=[DataRequired()])
    subtitle = StringField("Subtitle", validators=[DataRequired()])
    username = StringField("Username", validators=[DataRequired()])
    img_url = StringField("Blog Image Url", validators=[DataRequired()])

    content = CKEditorField("Blog Content", validators=[DataRequired()])
    submit = SubmitField("Submit Post")


class RegisterForm(FlaskForm):
    email = EmailField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8)])
    username = StringField("Username", validators=[DataRequired()])
    submit = SubmitField("Sign Up")


class LoginForm(FlaskForm):
    email = EmailField("Email", validators=[DataRequired(), Email()])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=8)])
    submit = SubmitField("Login")


class CommentForm(FlaskForm):
    comment = CKEditorField("Comment", validators=[DataRequired()])
    submit = SubmitField("Submit Comment")


@login_manager.user_loader
def load_user(user_id):
    return db.get_or_404(User, user_id)


def admin_only(restricted_routes):
    @wraps(restricted_routes)
    def authorised_user(*args, **kwargs):
        if current_user.get_id() == "1":
            return restricted_routes(*args, **kwargs)
        else:
            return render_template("error.html")

    return authorised_user


@app.route("/", methods=["POST", "GET"])
def home():
    available_posts = db.session.execute(db.select(Posts)).scalars().all()
    print(available_posts, "mangoes")
    return render_template("index.html", posts=available_posts)


@app.route("/addblog", methods=["POST", "GET"])
@admin_only
def add_blog():
    form = BlogForm()

    if form.validate_on_submit():
        post_data = {
            "title": form.title.data,
            "subtitle": form.subtitle.data,
            "user_name": form.username.data,
            "img_url": form.img_url.data,
            "content": nh3.clean(form.content.data),
            "user_id": int(current_user.get_id()),
        }
        new_post = Posts(**post_data)
        db.session.add(new_post)
        db.session.commit()

        return redirect(url_for("home"))
    return render_template("addblog.html", form=form)


@app.route("/viewblog/<int:id>", methods=["GET", "POST"])
def view_blog(id):
    current_blog = db.session.get(Posts, id)
    form = CommentForm()
    all_comments = (
        db.session.execute(db.select(Comments).where(Comments.post_id == id))
        .scalars()
        .all()
    )
    
    if form.validate_on_submit():
        comment = {
            "text": nh3.clean(form.comment.data),
            "user_id": int(current_user.get_id()),
            "post_id": id,
        }
        new_comment = Comments(**comment)
        db.session.add(new_comment)
        db.session.commit()

        return redirect(url_for("home"))

    return render_template(
        "viewblog.html", blog=current_blog, form=form, comments=all_comments
    )


@app.route("/editblog/<int:id>", methods=["GET", "POST"])
@admin_only
def edit_blog(id):
    current_blog = db.session.get(Posts, id)
    edit_form = BlogForm(
        title=current_blog.title,
        subtitle=current_blog.subtitle,
        username=current_blog.user_name,
        img_url=current_blog.img_url,
        content=current_blog.content,
    )
    if edit_form.validate_on_submit():

        current_blog.title = edit_form.title.data
        current_blog.subtitle = edit_form.subtitle.data
        current_blog.user_name = edit_form.username.data
        current_blog.img_url = edit_form.img_url.data
        current_blog.content = nh3.clean(edit_form.content.data)

        db.session.commit()
        return redirect(url_for("home"))
    return render_template("editblog.html", blog=current_blog, form=edit_form)


@app.route("/delete/<int:id>", methods=["POST", "GET"])
@admin_only
def delete_blog(id):
    current_blog = db.session.get(Posts, id)
    db.session.delete(current_blog)
    db.session.commit()
    return redirect(url_for("home"))


@app.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        user_data = {
            "email": form.email.data,
            "password": generate_password_hash(
                form.password.data, method="scrypt", salt_length=16
            ),
            "username": form.username.data,
        }
        user_exists = db.session.execute(
            db.select(User).where(User.email == user_data["email"])
        ).scalar_one_or_none()
        if not user_exists:
            new_user = User(**user_data)
            db.session.add(new_user)
            db.session.commit()
            login_user(user_exists)
            return redirect(url_for("home"))
        else:
            flash(
                message="You have already signed up with that email, login instead.",
                category="registererr",
            )
            return redirect(url_for("login"))
    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user_exists = db.session.execute(
            db.select(User).where(User.email == form.email.data)
        ).scalar_one_or_none()

        if not user_exists:
            flash(message="Email does not exist, please try again", category="emailerr")

        elif not check_password_hash(
            pwhash=user_exists.password, password=form.password.data
        ):
            flash(
                message="Incorrect password, please try again", category="passworderr"
            )

        else:
            login_user(user_exists)
            return redirect(url_for("home"))
    return render_template("login.html", form=form)


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)
