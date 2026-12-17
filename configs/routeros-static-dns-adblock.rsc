# TEMPLATE: перенаправление рекламных доменов mail.ru/Яндекса через AdGuard Home
# и поднятие этих записей выше wildcard-правил (mail.ru, yandex.ru и т.п.).
# Замените <ADGUARD_VETH_CONTAINER_IP>.
# Внимание: сначала проверьте, какие записи уже существуют в /ip dns static.

/ip dns forwarders add name="AdGuardHome" dns-servers="<ADGUARD_VETH_CONTAINER_IP>"

:local domains {
  "ad.mail.ru"; "alt-ad.mail.ru"; "metrics.viqeo.tv"; "mytopf.com"; "rabbitcounter.com";
  "relap.mail.ru"; "top-fwz1.mail.ru"; "tracker-api.my.com"; "1l-hit.mail.ru";
  "ad4.mail.ru"; "ads.vk.com"; "ads.vk.ru"; "an.mail.ru"; "r0.mail.ru"; "r0.mradx.net";
  "r1.mail.ru"; "reklama.mail.ru"; "rs.mail.ru"; "t.mail.ru"; "adfox.ru";
  "adfox.yandex.ru"; "ads.yandex.ru"; "an.yandex.ru"; "appmetrica.yandex.com";
  "appmetrica.yandex.net"; "clck.yandex.ru"; "mc.yandex.ru"; "yads.tech";
  "yandexadexchange.net"; "yandexmetrica.com"; "adfstat.yandex.ru"; "adsdk.yandex.ru";
  "amc.yandex.ru"; "analytics.mobile.yandex.net"; "clck.yandex.com"; "informer.yandex.ru";
  "log.strm.yandex.ru"; "mc.yandex.com"; "mc.yango.com"; "ads.mail.ru"; "adriver.ru"
}

:foreach d in=$domains do={
  :if ([:len [/ip dns static find where name=$d]] = 0) do={
    /ip dns static add name=$d type=FWD forward-to="AdGuardHome" match-subdomain=yes comment="AdGuardHome"
  } else={
    /ip dns static set [find where name=$d] disabled=no forward-to="AdGuardHome"
  }
}

# Поднять все записи AdGuardHome выше wildcard-записей (порядок в RouterOS важен).
:foreach i in=[/ip dns static find where forward-to="AdGuardHome"] do={
  /ip dns static move $i destination=0
}

/ip dns cache flush
