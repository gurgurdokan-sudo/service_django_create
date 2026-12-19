from django.contrib.auth.decorators import login_not_required
from django.shortcuts import render


@login_not_required
def home(request):
    public_site_data = {
        "officeInfo": {
            "name": "民の家",
            "serviceType": "地域密着型通所介護",
            "postalCode": "352-0014",
            "address": "埼玉県新座市栄５丁目１−１０",
            "phone": "0484821877",
            "businessDays": "月〜土曜",
            "businessHours": "9:00〜18:00（延長可）",
            "holidays": "日曜定休（年末年始・夏期休暇・祝日等は休みあり）",
            "access": "",
            "mapUrl": "https://www.google.com/maps/place/%E9%80%9A%E6%89%80%E4%BB%8B%E8%AD%B7%E4%BA%8B%E6%A5%AD%E6%89%80+%E6%B0%91%E3%81%AE%E5%AE%B6/@35.7745434,139.5798814,17z/data=!3m1!4b1!4m6!3m5!1s0x6018e930a6e78857:0xa7e40ebccbe4f9e5!8m2!3d35.7745434!4d139.5824563!16s%2Fg%2F11qpwkls1x?entry=ttu&g_ep=EgoyMDI2MTIwOS4wIKXMDSoASAFQAw%3D%3D",
            "careManagerNote": "",
        }
    }

    return render(
        request,
        "dashboard/home.html",
        {"public_site_data": public_site_data},
    )