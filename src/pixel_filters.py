"""Pillow-only pixel-art preprocessing. Preserve the alpha channel."""
METHODS={'standard':'標準','outline':'輪郭強調','contrast':'コントラスト強調','combined':'輪郭＋コントラスト'}
def validate(method,strength):
    if method not in METHODS:raise ValueError('不明な変換方式: '+str(method))
    if type(strength) is not int or not 0<=strength<=100:raise ValueError('強度は0〜100の整数')

def resize(rgba,size,method='standard',strength=50):
    from PIL import Image,ImageFilter,ImageEnhance,ImageChops
    validate(method,strength)
    if method=='standard' or strength==0:return rgba.resize(size,Image.Resampling.BOX)
    # Work near the target scale so filter radii track the output pixel grid.
    work=rgba.resize((size[0]*3,size[1]*3),Image.Resampling.BOX)
    alpha=work.getchannel('A')
    # Composite onto a neutral background before filtering; transparent RGB is undefined.
    rgb=Image.new('RGB',work.size,(128,128,128));rgb.paste(work.convert('RGB'),mask=alpha)
    s=strength/100
    if method in ('contrast','combined'):
        rgb=ImageEnhance.Contrast(rgb).enhance(1+0.65*s)
        rgb=ImageEnhance.Color(rgb).enhance(1+0.2*s)
    if method in ('outline','combined'):
        sharp=rgb.filter(ImageFilter.UnsharpMask(radius=1.3,percent=round(40+160*s),threshold=4))
        # Modest dark-line widening before averaging, not arbitrary black edge drawing.
        dark=sharp.filter(ImageFilter.MinFilter(3))
        rgb=Image.blend(sharp,dark,0.30*s)
    result=rgb.resize(size,Image.Resampling.BOX).convert('RGBA')
    result.putalpha(rgba.getchannel('A').resize(size,Image.Resampling.BOX))
    return result
