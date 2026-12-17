:local healthy false
:do {
    :local r [/tool fetch url="http://<ADGUARD_VETH_CONTAINER_IP>:3000/login.html" mode=http output=user as-value duration=3s]
    :if (($r->"status") = "finished" and ($r->"code") = 200) do={:set healthy true}
} on-error={}
:local doh [/ip dns get use-doh-server]
:if ($healthy) do={
    :if ([:len $doh] > 0) do={
        /ip dns set use-doh-server="" servers=<ADGUARD_VETH_CONTAINER_IP>
        /ip dns cache flush
        :log warning "DNS failover: AdGuard Home recovered, switched back to <ADGUARD_VETH_CONTAINER_IP>"
    }
} else={
    :if ($doh != "https://8.8.8.8/dns-query") do={
        /ip dns set use-doh-server="https://8.8.8.8/dns-query" servers=9.9.9.9,1.1.1.1 verify-doh-cert=yes
        /ip dns cache flush
        :log warning "DNS failover: AdGuard Home unavailable, switched to DoH https://8.8.8.8/dns-query"
    }
}
