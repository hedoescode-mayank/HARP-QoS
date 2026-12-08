#!/usr/bin/env bash
# Checks whether this machine can run the testbed. Prints PASS/FAIL per item; never changes anything.
export PATH="/usr/sbin:/sbin:$PATH"
fail=0; chk(){ if eval "$2" >/dev/null 2>&1; then echo "PASS  $1"; else echo "FAIL  $1   -> $3"; fail=1; fi; }
echo "kernel: $(uname -r)  distro: $(. /etc/os-release; echo $PRETTY_NAME)"
chk "root or sudo"            '[ "$(id -u)" -eq 0 ] || sudo -n true'         "run: sudo -v"
chk "ip (iproute2)"           'command -v ip'                                "apt install iproute2"
chk "tc"                      'command -v tc'                                "apt install iproute2"
chk "nft"                     'command -v nft'                               "apt install nftables"
chk "iperf3"                  'command -v iperf3'                            "apt install iperf3"
chk "ping"                    'command -v ping'                              "apt install iputils-ping"
chk "python>=3.10"            'python3 -c "import sys;sys.exit(sys.version_info<(3,10))"' "install python3.10+"
chk "module sch_cake"         'sudo modprobe sch_cake'                       "kernel lacks CAKE: use a stock Debian/Ubuntu kernel (not WSL2/container)"
chk "module ifb"              'sudo modprobe ifb'                            "kernel lacks IFB"
chk "module sch_netem"        'sudo modprobe sch_netem'                      "install linux-modules-extra-$(uname -r)"
chk "module act_ctinfo"       'sudo modprobe act_ctinfo'                     "needed for the ingress mark-restore path (C2)"
chk "module act_ct"           'sudo modprobe act_ct'                         "needed for tc 'action ct' (verify in docs/04)"
chk "netns creatable"         'sudo ip netns add harp_probe && sudo ip netns del harp_probe' "containers often forbid this: use a VM"
chk "cake usable in netns"    'sudo ip netns add harp_p2 && sudo ip netns exec harp_p2 ip link add d0 type dummy && sudo ip netns exec harp_p2 tc qdisc add dev d0 root cake bandwidth 10mbit; r=$?; sudo ip netns del harp_p2; exit $r' "see docs/11_ERROR_PLAYBOOK.md"
echo; [ $fail -eq 0 ] && echo "ALL PASS" || { echo "SOME FAILED - fix before continuing (see docs/11_ERROR_PLAYBOOK.md)"; exit 1; }
