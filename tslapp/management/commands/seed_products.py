import os
import urllib.request
from django.core.management.base import BaseCommand
from django.utils.text import slugify
from tslapp.models import ProductCategory, Product, ProductVariant


IMAGES = {
    # Branded Apparel
    "branded-tshirt.jpg":               "https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?w=600",
    "branded-polo-shirt.jpg":           "https://images.unsplash.com/photo-1586363104862-3a5e2ab60d99?w=600",
    "branded-hoodie.jpg":               "https://images.unsplash.com/photo-1556821840-3a63f15732ce?w=600",
    "branded-cap.jpg":                  "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=600",
    "branded-jacket.jpg":               "https://images.unsplash.com/photo-1591047139829-d91aecb6caea?w=600",
    "branded-apron.jpg":                "https://images.unsplash.com/photo-1556909114-f6e7ad7d3136?w=600",
    # Drinkware
    "branded-mug.jpg":                  "https://images.unsplash.com/photo-1514228742587-6b1558fcca3d?w=600",
    "branded-tumbler.jpg":              "https://images.unsplash.com/photo-1602143407151-7111542de6e8?w=600",
    "branded-water-bottle.jpg":         "https://images.unsplash.com/photo-1523362628745-0c100150b504?w=600",
    # Print & Stationery
    "business-card.jpg":                "https://images.unsplash.com/photo-1572021335469-31706a17aaef?w=600",
    "flyer-printing.jpg":               "https://images.unsplash.com/photo-1586953208448-b95a79798f07?w=600",
    "letterhead.jpg":                   "https://images.unsplash.com/photo-1450101499163-c8848c66ca85?w=600",
    "envelope-printing.jpg":            "https://images.unsplash.com/photo-1579722821273-0f6c7d44362f?w=600",
    "brochure-printing.jpg":            "https://images.unsplash.com/photo-1568667256549-094345857637?w=600",
    "compliment-slip.jpg":              "https://images.unsplash.com/photo-1434030216411-0b793f4b6f47?w=600",
    # Banners & Signage
    "large-banner.jpg":                 "https://images.unsplash.com/photo-1626785774573-4b799315345d?w=600",
    "rollup-banner.jpg":                "https://images.unsplash.com/photo-1561070791-2526d30994b5?w=600",
    "teardrop-flag.jpg":                "https://images.unsplash.com/photo-1601584115197-04ecc0da31d7?w=600",
    "signboard.jpg":                    "https://images.unsplash.com/photo-1555041469-a586c61ea9bc?w=600",
    # Promotional Items
    "branded-pen.jpg":                  "https://images.unsplash.com/photo-1585336261022-680e295ce3fe?w=600",
    "branded-notepad.jpg":              "https://images.unsplash.com/photo-1531346878377-a5be20888e57?w=600",
    "branded-tote-bag.jpg":             "https://images.unsplash.com/photo-1544816565-aa8c1166648f?w=600",
    "branded-lanyard.jpg":              "https://images.unsplash.com/photo-1609710228159-0fa9bd7c0827?w=600",
    "branded-mousepad.jpg":             "https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?w=600",
    "branded-umbrella.jpg":             "https://images.unsplash.com/photo-1558618666-fcd25c85cd64?w=600",
}


class Command(BaseCommand):
    help = 'Seed categories, products and variants for TSL branding & printing company'

    def handle(self, *args, **kwargs):
        # ── Download images ────────────────────────────────────────
        img_dir = os.path.join('media', 'products')
        os.makedirs(img_dir, exist_ok=True)
        self.stdout.write('Downloading images...')
        for filename, url in IMAGES.items():
            dest = os.path.join(img_dir, filename)
            if not os.path.exists(dest):
                try:
                    urllib.request.urlretrieve(url, dest)
                    self.stdout.write(f'  ✓ {filename}')
                except Exception as e:
                    self.stdout.write(self.style.WARNING(f'  ✗ {filename}: {e}'))
            else:
                self.stdout.write(f'  — {filename} already exists')

        # ── Categories ─────────────────────────────────────────────
        self.stdout.write('\nCreating categories...')
        cats = {}
        category_data = [
            dict(
                name='Branded Apparel',
                slug='branded-apparel',
                description='Custom printed and embroidered T-shirts, polos, hoodies, caps, jackets & uniforms for corporate, events, and promotions.',
            ),
            dict(
                name='Drinkware',
                slug='drinkware',
                description='Branded mugs, tumblers and water bottles — ideal for corporate gifting, events, and giveaways.',
            ),
            dict(
                name='Print & Stationery',
                slug='print-stationery',
                description='Professional printing of business cards, letterheads, envelopes, flyers, brochures, compliment slips and more.',
            ),
            dict(
                name='Banners & Signage',
                slug='banners-signage',
                description='Large format printing — flex banners, roll-up banners, teardrop flags, and outdoor signage for events and businesses.',
            ),
            dict(
                name='Promotional Items',
                slug='promotional-items',
                description='Branded pens, notepads, tote bags, lanyards, mousepads, umbrellas and other corporate giveaway items.',
            ),
        ]
        for c in category_data:
            obj, created = ProductCategory.objects.get_or_create(
                slug=c['slug'],
                defaults={
                    'name': c['name'],
                    'description': c['description'],
                    'is_active': True,
                }
            )
            cats[c['slug']] = obj
            status = 'Created' if created else 'Exists'
            self.stdout.write(f'  {status}: {obj.name}')

        # ── Products ───────────────────────────────────────────────
        self.stdout.write('\nCreating products...')
        products_data = [

            # ── Branded Apparel ───────────────────────────────────
            dict(
                name='Custom Branded T-Shirt',
                category='branded-apparel',
                description='High-quality 100% cotton T-shirt custom screen-printed or DTF-printed with your logo, design or event artwork. Available in a wide range of colours and sizes. Perfect for corporate events, staff uniforms, school wear, and promotional giveaways across Nigeria.',
                base_price=3500.00, sale_price=None,
                image='products/branded-tshirt.jpg',
                tags=['apparel', 'tshirt', 'corporate', 'uniform', 'events'],
                is_featured=True,
                variants=[
                    ('S', 'White'), ('M', 'White'), ('L', 'White'), ('XL', 'White'), ('XXL', 'White'),
                    ('S', 'Black'), ('M', 'Black'), ('L', 'Black'), ('XL', 'Black'), ('XXL', 'Black'),
                    ('S', 'Navy'),  ('M', 'Navy'),  ('L', 'Navy'),  ('XL', 'Navy'),  ('XXL', 'Navy'),
                    ('S', 'Red'),   ('M', 'Red'),   ('L', 'Red'),   ('XL', 'Red'),   ('XXL', 'Red'),
                ],
            ),
            dict(
                name='Embroidered Polo Shirt',
                category='branded-apparel',
                description='Premium polo shirt with embroidered company logo on the chest. Professional finish ideal for corporate uniforms, banks, schools, hotels, and staff wear. Breathable pique fabric with a smart collar. Minimum order 10 pieces.',
                base_price=6500.00, sale_price=5500.00,
                image='products/branded-polo-shirt.jpg',
                tags=['apparel', 'polo', 'corporate', 'uniform', 'embroidery'],
                is_featured=True,
                variants=[
                    ('S', 'White'), ('M', 'White'), ('L', 'White'), ('XL', 'White'), ('XXL', 'White'),
                    ('S', 'Black'), ('M', 'Black'), ('L', 'Black'), ('XL', 'Black'), ('XXL', 'Black'),
                    ('S', 'Navy'),  ('M', 'Navy'),  ('L', 'Navy'),  ('XL', 'Navy'),  ('XXL', 'Navy'),
                    ('S', 'Royal Blue'), ('M', 'Royal Blue'), ('L', 'Royal Blue'), ('XL', 'Royal Blue'),
                ],
            ),
            dict(
                name='Custom Logo Hoodie',
                category='branded-apparel',
                description='Warm fleece hoodie with your brand printed or embroidered on the front or back. Great for corporate casual wear, sports teams, school clubs, and branded merchandise. Thick 320gsm fleece.',
                base_price=9500.00, sale_price=None,
                image='products/branded-hoodie.jpg',
                tags=['apparel', 'hoodie', 'corporate', 'events'],
                is_featured=False,
                variants=[
                    ('S', 'Grey'),  ('M', 'Grey'),  ('L', 'Grey'),  ('XL', 'Grey'),  ('XXL', 'Grey'),
                    ('S', 'Black'), ('M', 'Black'), ('L', 'Black'), ('XL', 'Black'), ('XXL', 'Black'),
                    ('S', 'Navy'),  ('M', 'Navy'),  ('L', 'Navy'),  ('XL', 'Navy'),
                ],
            ),
            dict(
                name='Branded Face Cap',
                category='branded-apparel',
                description='6-panel cap with embroidered or printed logo on the front panel. Adjustable strap for universal fit. Popular corporate giveaway, events souvenir, and team merchandise item in Nigeria.',
                base_price=2500.00, sale_price=None,
                image='products/branded-cap.jpg',
                tags=['apparel', 'cap', 'headwear', 'corporate', 'events', 'giveaway'],
                is_featured=True,
                variants=[
                    ('One Size', 'Black'),
                    ('One Size', 'White'),
                    ('One Size', 'Navy'),
                    ('One Size', 'Red'),
                    ('One Size', 'Royal Blue'),
                    ('One Size', 'Khaki'),
                ],
            ),
            dict(
                name='Branded Corporate Jacket',
                category='branded-apparel',
                description='Smart corporate jacket with embroidered logo on the chest and back. Available in fleece, softshell, or windbreaker styles. Ideal for company uniforms, security outfits, and branded staff wear.',
                base_price=18000.00, sale_price=15000.00,
                image='products/branded-jacket.jpg',
                tags=['apparel', 'jacket', 'corporate', 'uniform', 'premium'],
                is_featured=False,
                variants=[
                    ('S', 'Black'), ('M', 'Black'), ('L', 'Black'), ('XL', 'Black'), ('XXL', 'Black'),
                    ('S', 'Navy'),  ('M', 'Navy'),  ('L', 'Navy'),  ('XL', 'Navy'),
                ],
            ),
            dict(
                name='Branded Apron',
                category='branded-apparel',
                description='Durable cotton or poly-cotton apron with custom printed or embroidered logo. Perfect for restaurants, bakeries, salons, hospitals, and corporate kitchen/service staff. Available in bib and waist styles.',
                base_price=4500.00, sale_price=None,
                image='products/branded-apron.jpg',
                tags=['apparel', 'apron', 'uniform', 'hospitality'],
                is_featured=False,
                variants=[
                    ('One Size', 'White'),
                    ('One Size', 'Black'),
                    ('One Size', 'Navy'),
                    ('One Size', 'Red'),
                ],
            ),

            # ── Drinkware ─────────────────────────────────────────
            dict(
                name='Branded Ceramic Mug',
                category='drinkware',
                description='Classic 11oz white ceramic mug with full-colour logo print. Dishwasher safe. A popular corporate gift item and event giveaway in Nigeria. Sold individually or in bulk. Custom gift box packaging available.',
                base_price=2800.00, sale_price=None,
                image='products/branded-mug.jpg',
                tags=['drinkware', 'mug', 'gifting', 'corporate', 'giveaway'],
                is_featured=True,
                variants=[
                    ('One Size', 'White'),
                    ('One Size', 'Black'),
                    ('One Size', 'Coloured Handle'),
                ],
            ),
            dict(
                name='Branded Stainless Steel Tumbler',
                category='drinkware',
                description='Double-walled vacuum-insulated stainless steel tumbler with laser-engraved or printed logo. Keeps drinks hot or cold for hours. A premium branded gift for executives, clients, and end-of-year corporate hampers.',
                base_price=7500.00, sale_price=6000.00,
                image='products/branded-tumbler.jpg',
                tags=['drinkware', 'tumbler', 'premium', 'gifting', 'corporate'],
                is_featured=True,
                variants=[
                    ('One Size', 'Silver'),
                    ('One Size', 'Black'),
                    ('One Size', 'Rose Gold'),
                    ('One Size', 'White'),
                ],
            ),
            dict(
                name='Branded Water Bottle',
                category='drinkware',
                description='BPA-free reusable water bottle with your brand printed in full colour. Eco-friendly choice for corporate events, gyms, outdoor promotions, and school programs. 750ml capacity.',
                base_price=4000.00, sale_price=None,
                image='products/branded-water-bottle.jpg',
                tags=['drinkware', 'bottle', 'eco', 'events', 'giveaway'],
                is_featured=False,
                variants=[
                    ('One Size', 'Blue'),
                    ('One Size', 'Black'),
                    ('One Size', 'White'),
                    ('One Size', 'Red'),
                ],
            ),

            # ── Print & Stationery ────────────────────────────────
            dict(
                name='Business Card Printing',
                category='print-stationery',
                description='Full-colour double-sided business card printing on 350gsm or 400gsm premium cardstock. Matt lamination, gloss lamination, or spot UV finishes available. Standard size 85mm x 55mm. Fast turnaround — 24 to 48 hours in Port Harcourt.',
                base_price=5000.00, sale_price=3500.00,
                image='products/business-card.jpg',
                tags=['print', 'business-card', 'stationery', 'corporate'],
                is_featured=True,
                variants=[
                    ('100 pcs', 'Matt Lamination'),
                    ('100 pcs', 'Gloss Lamination'),
                    ('100 pcs', 'Spot UV'),
                    ('250 pcs', 'Matt Lamination'),
                    ('250 pcs', 'Gloss Lamination'),
                    ('500 pcs', 'Matt Lamination'),
                    ('500 pcs', 'Gloss Lamination'),
                ],
            ),
            dict(
                name='Flyer Printing',
                category='print-stationery',
                description='Vibrant full-colour flyer printing for events, promotions, campaigns, church programs, political campaigns, and business advertising. Available in A4, A5, and DL sizes on 135gsm or 170gsm gloss or silk paper.',
                base_price=15000.00, sale_price=None,
                image='products/flyer-printing.jpg',
                tags=['print', 'flyer', 'marketing', 'events', 'advertising'],
                is_featured=True,
                variants=[
                    ('500 pcs – A5', 'Gloss'),
                    ('500 pcs – A5', 'Silk'),
                    ('1000 pcs – A5', 'Gloss'),
                    ('1000 pcs – A5', 'Silk'),
                    ('500 pcs – A4', 'Gloss'),
                    ('1000 pcs – A4', 'Gloss'),
                ],
            ),
            dict(
                name='Letterhead Printing',
                category='print-stationery',
                description='Professional branded letterhead printing for companies, NGOs, government agencies, and organisations. Printed on 80gsm or 100gsm bond paper with your logo, address, and contact details. Single or double-sided.',
                base_price=18000.00, sale_price=None,
                image='products/letterhead.jpg',
                tags=['print', 'letterhead', 'stationery', 'corporate', 'office'],
                is_featured=False,
                variants=[
                    ('500 pcs – A4', 'Single-Sided'),
                    ('500 pcs – A4', 'Double-Sided'),
                    ('1000 pcs – A4', 'Single-Sided'),
                    ('1000 pcs – A4', 'Double-Sided'),
                ],
            ),
            dict(
                name='Envelope Printing',
                category='print-stationery',
                description='Custom branded envelope printing with your company logo, return address, and brand colours. Available in DL, C5 (A5), and C4 (A4) sizes. Printed on white or brown kraft envelopes. Ideal for corporate correspondence.',
                base_price=12000.00, sale_price=None,
                image='products/envelope-printing.jpg',
                tags=['print', 'envelope', 'stationery', 'corporate', 'office'],
                is_featured=False,
                variants=[
                    ('250 pcs – DL', 'White'),
                    ('500 pcs – DL', 'White'),
                    ('250 pcs – C5', 'White'),
                    ('500 pcs – C5', 'White'),
                    ('250 pcs – C4', 'White'),
                ],
            ),
            dict(
                name='Brochure & Catalogue Printing',
                category='print-stationery',
                description='High-quality full-colour brochure and catalogue printing for businesses, real estate, schools, hospitals, and NGOs. Available in bi-fold, tri-fold, and saddle-stitched booklet formats on premium gloss or silk paper.',
                base_price=35000.00, sale_price=28000.00,
                image='products/brochure-printing.jpg',
                tags=['print', 'brochure', 'catalogue', 'marketing', 'corporate'],
                is_featured=True,
                variants=[
                    ('100 pcs – A4 Bi-fold', 'Gloss'),
                    ('100 pcs – A4 Tri-fold', 'Gloss'),
                    ('250 pcs – A4 Bi-fold', 'Gloss'),
                    ('250 pcs – A4 Tri-fold', 'Gloss'),
                    ('100 pcs – A4 Booklet', 'Gloss'),
                ],
            ),
            dict(
                name='Compliment Slip Printing',
                category='print-stationery',
                description='Branded compliment slips printed on 100gsm paper with your logo and company details. Standard DL size (1/3 A4). Ideal for corporate gifting, packaging inserts, and professional correspondence.',
                base_price=8000.00, sale_price=None,
                image='products/compliment-slip.jpg',
                tags=['print', 'compliment-slip', 'stationery', 'corporate'],
                is_featured=False,
                variants=[
                    ('500 pcs', 'Single-Sided'),
                    ('500 pcs', 'Double-Sided'),
                    ('1000 pcs', 'Single-Sided'),
                ],
            ),

            # ── Banners & Signage ─────────────────────────────────
            dict(
                name='Large Format Flex Banner',
                category='banners-signage',
                description='High-resolution full-colour outdoor flex banner printing for events, shops, churches, political campaigns, product launches, and roadside advertising. Printed on 440gsm or 550gsm flex material. Hem and eyelet finishing included. Any custom size available.',
                base_price=8000.00, sale_price=None,
                image='products/large-banner.jpg',
                tags=['banner', 'signage', 'outdoor', 'events', 'advertising', 'print'],
                is_featured=True,
                variants=[
                    ('3ft x 6ft', 'Standard Flex'),
                    ('4ft x 6ft', 'Standard Flex'),
                    ('4ft x 8ft', 'Standard Flex'),
                    ('6ft x 10ft', 'Standard Flex'),
                    ('8ft x 12ft', 'Standard Flex'),
                    ('3ft x 6ft', 'Backlit Flex'),
                    ('4ft x 8ft', 'Backlit Flex'),
                ],
            ),
            dict(
                name='Roll-Up / Pull-Up Banner Stand',
                category='banners-signage',
                description='Premium retractable roll-up banner stand with full-colour print. 85cm x 200cm standard size. Comes with aluminium base stand and carrying bag with print included. Ideal for exhibitions, trade shows, conferences, product launches, and indoor branding.',
                base_price=35000.00, sale_price=28000.00,
                image='products/rollup-banner.jpg',
                tags=['banner', 'rollup', 'signage', 'events', 'exhibition', 'corporate'],
                is_featured=True,
                variants=[
                    ('85cm x 200cm', 'Standard Aluminium Stand'),
                    ('100cm x 200cm', 'Standard Aluminium Stand'),
                    ('85cm x 200cm', 'Premium Gold Stand'),
                ],
            ),
            dict(
                name='Teardrop / Feather Flag',
                category='banners-signage',
                description='Eye-catching outdoor feather or teardrop flag with full-colour dye-sublimation print. Includes ground spike, cross base, or car base options. Perfect for car dealerships, filling stations, fast food outlets, churches, and outdoor events in Nigeria.',
                base_price=25000.00, sale_price=None,
                image='products/teardrop-flag.jpg',
                tags=['banner', 'flag', 'signage', 'outdoor', 'events', 'advertising'],
                is_featured=False,
                variants=[
                    ('Small – 2.8m', 'Ground Spike'),
                    ('Medium – 3.5m', 'Ground Spike'),
                    ('Large – 4.5m', 'Ground Spike'),
                    ('Medium – 3.5m', 'Cross Base'),
                    ('Medium – 3.5m', 'Car Base'),
                ],
            ),
            dict(
                name='Outdoor Signboard / Fascia Board',
                category='banners-signage',
                description='Durable outdoor signboard and fascia board for shops, offices, salons, and businesses. Printed on 3mm aluminium composite panel (ACP) or corflute. UV-resistant inks for long outdoor life. Custom sizes available. Installation available in Port Harcourt.',
                base_price=45000.00, sale_price=None,
                image='products/signboard.jpg',
                tags=['signage', 'signboard', 'outdoor', 'shop', 'corporate'],
                is_featured=False,
                variants=[
                    ('2ft x 4ft', 'Aluminium Composite'),
                    ('3ft x 6ft', 'Aluminium Composite'),
                    ('4ft x 8ft', 'Aluminium Composite'),
                    ('2ft x 4ft', 'Corflute'),
                    ('3ft x 6ft', 'Corflute'),
                ],
            ),

            # ── Promotional Items ─────────────────────────────────
            dict(
                name='Branded Pen',
                category='promotional-items',
                description='Branded ballpoint pens with your logo printed or engraved on the barrel. Smooth writing in black or blue ink. A classic and affordable corporate giveaway and event souvenir. Minimum order 50 pieces.',
                base_price=500.00, sale_price=None,
                image='products/branded-pen.jpg',
                tags=['promo', 'pen', 'giveaway', 'stationery', 'corporate', 'events'],
                is_featured=False,
                variants=[
                    ('50 pcs', 'Black Ink'),
                    ('50 pcs', 'Blue Ink'),
                    ('100 pcs', 'Black Ink'),
                    ('100 pcs', 'Blue Ink'),
                    ('500 pcs', 'Black Ink'),
                ],
            ),
            dict(
                name='Branded Notepad',
                category='promotional-items',
                description='A5 or A4 spiral-bound notepad with your logo and brand colours printed on every page or the cover. 50 sheets per pad. Ideal for meetings, AGMs, conferences, training sessions, and client gifting.',
                base_price=2500.00, sale_price=None,
                image='products/branded-notepad.jpg',
                tags=['promo', 'notepad', 'stationery', 'corporate', 'events', 'gifting'],
                is_featured=False,
                variants=[
                    ('A5 – 50 sheets', 'Spiral Bound'),
                    ('A5 – 50 sheets', 'Perfect Bound'),
                    ('A4 – 50 sheets', 'Spiral Bound'),
                    ('A4 – 50 sheets', 'Perfect Bound'),
                ],
            ),
            dict(
                name='Branded Tote Bag',
                category='promotional-items',
                description='Heavy-duty natural canvas or non-woven tote bag with custom screen-printed logo. Eco-friendly and reusable. Ideal for retail shops, NGO campaigns, FMCG promotions, events, and corporate gifting across Nigeria.',
                base_price=1800.00, sale_price=None,
                image='products/branded-tote-bag.jpg',
                tags=['promo', 'bag', 'tote', 'eco', 'events', 'giveaway'],
                is_featured=False,
                variants=[
                    ('One Size', 'Natural Canvas'),
                    ('One Size', 'White Non-Woven'),
                    ('One Size', 'Black Non-Woven'),
                    ('One Size', 'Navy Non-Woven'),
                ],
            ),
            dict(
                name='Branded Lanyard & ID Card Holder',
                category='promotional-items',
                description='Full-colour sublimation-printed lanyard with detachable ID badge holder. Standard 20mm width. Essential for corporate events, conferences, training, staff identification, and AGMs. Printed on both sides available.',
                base_price=1200.00, sale_price=None,
                image='products/branded-lanyard.jpg',
                tags=['promo', 'lanyard', 'events', 'corporate', 'id'],
                is_featured=True,
                variants=[
                    ('One Size', 'Black'),
                    ('One Size', 'Navy'),
                    ('One Size', 'Red'),
                    ('One Size', 'Royal Blue'),
                    ('One Size', 'Custom Colour'),
                ],
            ),
            dict(
                name='Branded Mousepad',
                category='promotional-items',
                description='Desk mousepad with full-colour custom print across the entire surface. Non-slip rubber base. A great desktop branding tool for offices, banks, and work-from-home corporate gifts. Available in standard and extended sizes.',
                base_price=2000.00, sale_price=None,
                image='products/branded-mousepad.jpg',
                tags=['promo', 'mousepad', 'office', 'corporate', 'gifting'],
                is_featured=False,
                variants=[
                    ('Standard – 25x20cm', 'Custom Print'),
                    ('Extended – 80x30cm', 'Custom Print'),
                    ('Large – 40x30cm', 'Custom Print'),
                ],
            ),
            dict(
                name='Branded Umbrella',
                category='promotional-items',
                description='High-quality branded umbrella with full-colour panel print of your logo and design. Available in golf, folding, and straight styles. Popular corporate gift, event giveaway, and end-of-year hamper item in Nigeria.',
                base_price=8500.00, sale_price=7000.00,
                image='products/branded-umbrella.jpg',
                tags=['promo', 'umbrella', 'gifting', 'corporate', 'premium', 'events'],
                is_featured=True,
                variants=[
                    ('One Size', 'Black – Folding'),
                    ('One Size', 'Navy – Folding'),
                    ('One Size', 'Black – Golf'),
                    ('One Size', 'Custom Colour – Golf'),
                    ('One Size', 'Black – Straight'),
                ],
            ),
        ]

        for p in products_data:
            variants = p.pop('variants')
            cat_slug = p.pop('category')
            image_path = p.pop('image')

            product, created = Product.objects.get_or_create(
                slug=slugify(p['name']),
                defaults={
                    **p,
                    'category': cats[cat_slug],
                    'image': image_path,
                    'is_active': True,
                }
            )

            if created:
                self.stdout.write(f'  Created: {product.name}')
                for size, color in variants:
                    ProductVariant.objects.get_or_create(
                        product=product,
                        size=size,
                        color=color,
                        defaults={'price': p['base_price']}
                    )
            else:
                self.stdout.write(f'  Skipped (exists): {product.name}')

        self.stdout.write(self.style.SUCCESS('\n✓ Done! 5 categories and 25 products seeded.'))