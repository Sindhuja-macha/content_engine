from text_gen  import generate_tagline as _tagline, generate_blog as _blog, generate_social_posts as _social
from image_gen import build_image_prompt as _build_prompt, generate_hero_image as _image
from video_gen import generate_promo_video as _video

# cfg-compatible wrappers (app.py passes cfg but modules don't need it)
def generate_tagline(cfg, product, audience, tone):          return _tagline(product, audience, tone)
def generate_blog_intro(cfg, product, audience, tone, t):    return _blog(product, audience, tone, t)
def generate_social_posts(cfg, product, tone, tagline):      return _social(product, tone, tagline)
def build_image_prompt(product, tone, tagline=""):            return _build_prompt(product, tone, tagline)
def generate_hero_image(cfg, prompt):                         return _image(prompt)
def generate_video(cfg, image_url, motion_prompt=""):             return _video(image_url, motion_prompt)
