:local chosen ""
:do {
    :local r [/tool fetch url="https://8.8.8.8/dns-query?dns=EjQBAAABAAAAAAAAB2V4YW1wbGUDY29tAAABAAE" mode=https output=user as-value check-certificate=no duration=3s]
    :if (($r->"code") = 200) do={:set chosen "https://8.8.8.8/dns-query"}
} on-error={}
:if ([:len ($chosen)] = 0) do={
    :do {
        :local r [/tool fetch url="https://8.8.4.4/dns-query?dns=EjQBAAABAAAAAAAAB2V4YW1wbGUDY29tAAABAAE" mode=https output=user as-value check-certificate=no duration=3s]
        :if (($r->"code") = 200) do={:set chosen "https://8.8.4.4/dns-query"}
    } on-error={}
}
:if ([:len ($chosen)] = 0) do={
    :do {
        :local r [/tool fetch url="https://1.1.1.1/dns-query?dns=EjQBAAABAAAAAAAAB2V4YW1wbGUDY29tAAABAAE" mode=https output=user as-value check-certificate=no duration=3s]
        :if (($r->"code") = 200) do={:set chosen "https://1.1.1.1/dns-query"}
    } on-error={}
}
:if ([:len ($chosen)] = 0) do={
    :do {
        :local r [/tool fetch url="https://1.0.0.1/dns-query?dns=EjQBAAABAAAAAAAAB2V4YW1wbGUDY29tAAABAAE" mode=https output=user as-value check-certificate=no duration=3s]
        :if (($r->"code") = 200) do={:set chosen "https://1.0.0.1/dns-query"}
    } on-error={}
}
:if ([:len ($chosen)] = 0) do={
    :do {
        :local r [/tool fetch url="https://94.140.14.14/dns-query?dns=EjQBAAABAAAAAAAAB2V4YW1wbGUDY29tAAABAAE" mode=https output=user as-value check-certificate=no duration=3s]
        :if (($r->"code") = 200) do={:set chosen "https://94.140.14.14/dns-query"}
    } on-error={}
}
:local cur [/ip dns get use-doh-server]
:if ([:len ($chosen)] = 0) do={
    :if ([:len ($cur)] > 0) do={
        /ip dns set use-doh-server="" servers=9.9.9.9,1.1.1.1 verify-doh-cert=yes
        /ip dns cache flush
        :log warning "DNS failover: all DoH unavailable, switched to plain DNS 9.9.9.9,1.1.1.1"
    }
} else={
    :if ($cur != $chosen) do={
        /ip dns set use-doh-server=$chosen servers=9.9.9.9,1.1.1.1 verify-doh-cert=yes
        /ip dns cache flush
        :if ($chosen = "https://8.8.8.8/dns-query") do={
            :log warning "DNS failover: restored primary DoH https://8.8.8.8/dns-query"
        } else={
            :log warning ("DNS failover: switched to " . $chosen)
        }
    }
}
