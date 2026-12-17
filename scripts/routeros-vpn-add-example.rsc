# TEMPLATE: добавление сайта example.com в группу AI (DOMAIN-SUFFIX) через mihomo.
# Для другой группы замените AI/AI_SUFFIX; для точного домена используйте AI_DOMAIN.

/container/envs/add list="MihomoProxyRoS" key="AI_SUFFIX" value="example.com"
# Если AI_SUFFIX уже есть, вместо add:
# /container/envs/set [find list="MihomoProxyRoS" key="AI_SUFFIX"] value="существующий-домен,example.com"

/ip dns static add name="example.com" type=FWD forward-to="MihomoProxyRoS" \
  address-list="MihomoProxyRoS" match-subdomain=yes comment="AI"

# Поднять выше wildcard-записей:
{ :local ids [/ip dns static find where name="example.com" type=FWD]; \
  :foreach i in=$ids do={ /ip dns static move $i destination=0 } }

/ip dns cache flush
/container/stop [find where comment="MihomoProxyRoS"]
:delay 5s
/container/start [find where comment="MihomoProxyRoS"]

# Проверка:
# :put [:resolve "www.example.com"]
# В ответе должен быть адрес из <FAKE_IP_RANGE>, а не реальный IP.
