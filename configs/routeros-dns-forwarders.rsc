# TEMPLATE: named forwarders и текущий DNS RouterOS.
# Замените <ADGUARD_VETH_CONTAINER_IP>, <MIHOMO_VETH_CONTAINER_IP> и при необходимости
# публичные DNS-серверы. Не запускать без проверки текущей конфигурации.

/ip dns forwarders add name="AdGuardHome" dns-servers="<ADGUARD_VETH_CONTAINER_IP>"

# Именованные forwarders, создаваемые установщиком mihomo-proxy-ros
# (если их ещё нет):
/ip dns forwarders add name="MihomoProxyRoS" dns-servers="<MIHOMO_VETH_CONTAINER_IP>" verify-doh-cert=no
/ip dns forwarders add name="Google" doh-servers="https://8.8.8.8/dns-query"
/ip dns forwarders add name="CloudFlare" doh-servers="https://1.1.1.1/dns-query"
/ip dns forwarders add name="Quad9" doh-servers="https://9.9.9.9/dns-query"
/ip dns forwarders add name="Yandex_DoH" doh-servers="https://77.88.8.88/dns-query"
/ip dns forwarders add name="XBOX" dns-servers=111.88.96.54,111.88.96.55
/ip dns forwarders add name="XBOX-DOH" doh-servers="https://xbox-dns.ru/dns-query"
/ip dns forwarders add name="Yandex" dns-servers=77.88.8.8,77.88.8.1 verify-doh-cert=no
/ip dns forwarders add name="Google8" dns-servers=8.8.8.8 verify-doh-cert=no

# Текущий режим: DNS-запросы идут в AdGuard Home (контейнер), без DoH на роутере.
/ip dns set use-doh-server="" servers="<ADGUARD_VETH_CONTAINER_IP>" verify-doh-cert=yes \
  allow-remote-requests=yes cache-size=15000KiB cache-max-ttl=1d \
  max-concurrent-queries=100 query-server-timeout=2s query-total-timeout=10s \
  doh-max-server-connections=10 doh-max-concurrent-queries=500 doh-timeout=5s
/ip dns cache flush
