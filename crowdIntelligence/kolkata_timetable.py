def generate_timetable():
    return [
        # HOWRAH - BANDEL LINE
        {"number":"37211","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"04:47","arrive":"05:45","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37213","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"05:30","arrive":"06:28","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37215","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"06:10","arrive":"07:08","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37217","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"07:15","arrive":"08:13","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37219","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"08:00","arrive":"08:58","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37221","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"09:05","arrive":"10:03","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37227","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"16:20","arrive":"17:18","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37229","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"17:30","arrive":"18:28","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37231","name":"HWH-BDC LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Bandel Jn","dest_code":"BDC","depart":"18:45","arrive":"19:43","line":"ER_MAIN","type":"LOCAL"},
        # HOWRAH - BURDWAN
        {"number":"37841","name":"HWH-BWN LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Burdwan","dest_code":"BWN","depart":"05:10","arrive":"07:20","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37843","name":"HWH-BWN LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Burdwan","dest_code":"BWN","depart":"06:30","arrive":"08:40","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37845","name":"HWH-BWN LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Burdwan","dest_code":"BWN","depart":"07:45","arrive":"09:55","line":"ER_MAIN","type":"LOCAL"},
        {"number":"37847","name":"HWH-BWN LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Burdwan","dest_code":"BWN","depart":"17:00","arrive":"19:10","line":"ER_MAIN","type":"LOCAL"},
        # HOWRAH - KATWA
        {"number":"37911","name":"HWH-KWAE LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Katwa","dest_code":"KWAE","depart":"06:00","arrive":"08:45","line":"ER_CHORD","type":"LOCAL"},
        {"number":"37913","name":"HWH-KWAE LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Katwa","dest_code":"KWAE","depart":"16:45","arrive":"19:30","line":"ER_CHORD","type":"LOCAL"},
        # SEALDAH - RANAGHAT
        {"number":"31211","name":"SDAH-RHA LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Ranaghat","dest_code":"RHA","depart":"05:15","arrive":"07:00","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31213","name":"SDAH-RHA LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Ranaghat","dest_code":"RHA","depart":"07:00","arrive":"08:45","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31215","name":"SDAH-RHA LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Ranaghat","dest_code":"RHA","depart":"08:15","arrive":"10:00","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31217","name":"SDAH-RHA LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Ranaghat","dest_code":"RHA","depart":"17:30","arrive":"19:15","line":"ER_SEALDAH","type":"LOCAL"},
        # SEALDAH - KRISHNANAGAR
        {"number":"31411","name":"SDAH-KNJ LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Krishnanagar","dest_code":"KNJ","depart":"06:10","arrive":"08:30","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31413","name":"SDAH-KNJ LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Krishnanagar","dest_code":"KNJ","depart":"17:45","arrive":"20:05","line":"ER_SEALDAH","type":"LOCAL"},
        # SEALDAH - BARASAT
        {"number":"31111","name":"SDAH-BT LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Barasat","dest_code":"BT","depart":"06:00","arrive":"06:50","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31113","name":"SDAH-BT LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Barasat","dest_code":"BT","depart":"07:45","arrive":"08:35","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31115","name":"SDAH-BT LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Barasat","dest_code":"BT","depart":"08:30","arrive":"09:20","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31117","name":"SDAH-BT LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Barasat","dest_code":"BT","depart":"18:00","arrive":"18:50","line":"ER_SEALDAH","type":"LOCAL"},
        # SEALDAH - NAIHATI
        {"number":"31311","name":"SDAH-NH LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Naihati Jn","dest_code":"NH","depart":"05:45","arrive":"07:10","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31313","name":"SDAH-NH LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Naihati Jn","dest_code":"NH","depart":"08:00","arrive":"09:25","line":"ER_SEALDAH","type":"LOCAL"},
        {"number":"31315","name":"SDAH-NH LOCAL","origin":"Sealdah","origin_code":"SDAH","dest":"Naihati Jn","dest_code":"NH","depart":"17:15","arrive":"18:40","line":"ER_SEALDAH","type":"LOCAL"},
        # HOWRAH - KHARAGPUR (SER)
        {"number":"68001","name":"HWH-KGP LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Kharagpur","dest_code":"KGP","depart":"05:50","arrive":"08:30","line":"SER_MAIN","type":"LOCAL"},
        {"number":"68003","name":"HWH-KGP LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Kharagpur","dest_code":"KGP","depart":"08:10","arrive":"10:50","line":"SER_MAIN","type":"LOCAL"},
        {"number":"68005","name":"HWH-KGP LOCAL","origin":"Howrah Jn","origin_code":"HWH","dest":"Kharagpur","dest_code":"KGP","depart":"18:20","arrive":"21:00","line":"SER_MAIN","type":"LOCAL"},
        # CIRCULAR RAILWAY
        {"number":"36061","name":"CIRCULAR LOCAL","origin":"Dum Dum Jn","origin_code":"DDJ","dest":"Dum Dum Jn","dest_code":"DDJ","depart":"07:00","arrive":"08:30","line":"CIRCULAR","type":"LOCAL"},
        {"number":"36063","name":"CIRCULAR LOCAL","origin":"Dum Dum Jn","origin_code":"DDJ","dest":"Dum Dum Jn","dest_code":"DDJ","depart":"17:30","arrive":"19:00","line":"CIRCULAR","type":"LOCAL"},
    ]

if __name__ == "__main__":
    trains = generate_timetable()
    print(f"Total trains: {len(trains)}")
    lines = {}
    for t in trains:
        lines[t['line']] = lines.get(t['line'], 0) + 1
    for line, count in sorted(lines.items()):
        print(f"  {line}: {count} trains")