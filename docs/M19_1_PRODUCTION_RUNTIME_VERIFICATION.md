# Audio worker runtime verification

This procedure observes the running production worker. It requires separate
authorization to access the production host and a host operator who can use the
actual Docker daemon, see its host PIDs and namespaces, and read their procfs and
cgroup files. Use Linux with Docker Compose, findmnt, df, ps, awk and readlink.
Record the UTC observation time, release identity and replica. Store evidence
privately. Share only the listed fields and redact private paths or identifiers
as appropriate. Avoid full Docker inspect, full Compose output, process
environments, raw decoder arguments, and database connection strings.

This procedure uses existing processes and read-only observations. The
deployment preflight and the synthetic upload mentioned in the M19 audit are
separate release checks that execute media workloads. They are outside this
procedure. An idle observation leaves live decoder enforcement unverified.

## Verify the deployed container

From the deployed release directory, use the actual Compose project name,
interpolation file, Docker context and overlays from the approved release
record. The production guide uses `/etc/nocta/deployment.env`. Add the
`-f deploy/compose.apparmor.yaml` argument only on deployments that use it
and append any approved overrides in their release order. The Compose service
is `worker`, whose command is `python manage.py process_audio`.
The distinct `email-worker` runs `process_email --require-release`.

```bash
date -u
docker version --format '{{.Client.Version}} {{.Server.Version}}'
docker compose version
docker info --format '{{.CgroupVersion}} {{.CgroupDriver}} {{json .SecurityOptions}} {{json .Warnings}}'
compose=(docker compose --env-file /etc/nocta/deployment.env -f deploy/compose.production.yaml)
# Append the recorded project option and deployment overlays if applicable.
"${compose[@]}" config --quiet
"${compose[@]}" ps --status running --no-trunc -q worker
```

Set `worker` to one of the returned IDs and repeat for each worker replica.
A missing or ambiguous match is unverified until the release project is
identified. Check that the running image ID maps to the approved image digest.

```bash
docker inspect --format '{{.Id}} state={{.State.Status}} pid={{.State.Pid}} started={{.State.StartedAt}}
project={{index .Config.Labels "com.docker.compose.project"}} service={{index .Config.Labels "com.docker.compose.service"}}
image={{.Image}} image_ref={{.Config.Image}} command={{json .Config.Cmd}} user={{.Config.User}}
nano_cpus={{.HostConfig.NanoCpus}} quota={{.HostConfig.CpuQuota}} period={{.HostConfig.CpuPeriod}}
memory={{.HostConfig.Memory}} pids={{.HostConfig.PidsLimit}}
cgroup_mode={{.HostConfig.CgroupnsMode}} cgroup_parent={{.HostConfig.CgroupParent}}
init={{.HostConfig.Init}} readonly={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}}
cap_add={{json .HostConfig.CapAdd}} cap_drop={{json .HostConfig.CapDrop}} security={{json .HostConfig.SecurityOpt}} apparmor={{.AppArmorProfile}}
pid_mode={{.HostConfig.PidMode}} network_mode={{.HostConfig.NetworkMode}} port_bindings={{json .HostConfig.PortBindings}}
tmpfs={{json .HostConfig.Tmpfs}}
{{range .Mounts}}mount {{.Type}} {{.Source}} -> {{.Destination}} rw={{.RW}}{{println}}{{end}}' "$worker"
image=$(docker inspect --format '{{.Image}}' "$worker")
docker image inspect --format '{{.Id}} {{json .RepoDigests}}' "$image"
docker inspect --format '{{range $name, $_ := .NetworkSettings.Networks}}{{println $name}}{{end}}' "$worker"
# Repeat for each printed network name, assigned to the network variable.
docker network inspect --format '{{.Name}} driver={{.Driver}} internal={{.Internal}}' "$network"
rootpid=$(docker inspect --format '{{.State.Pid}}' "$worker")
docker top "$worker" -eo pid,ppid,comm
awk '/^(Uid|Gid|Cap(Inh|Prm|Eff|Bnd|Amb)|NoNewPrivs|Seccomp):/' "/proc/$rootpid/status"
cat "/proc/$rootpid/attr/current" "/proc/$rootpid/uid_map" "/proc/$rootpid/gid_map"
```

Expected settings are UID/GID 1000 in the container, read-only root, init,
no privilege escalation, no added capabilities, ALL dropped and an enforcing
seccomp filter. Host-visible UID may be remapped. Expect the approved AppArmor
profile in enforce mode when applicable, one internal backend network, no
published ports or host PID/network mode, and only the media bind plus bounded
tmpfs as application-writable mounts. Image EXPOSE metadata is not a port
binding. Compare emitted security options with the approved policy. Seccomp
mode 2 proves a filter is active, but does not identify its contents. Record
existing healthy job completion or the existing private worker heartbeat as
supporting evidence of DB connectivity, without issuing jobs or network probes.

## Effective cgroups from the daemon host

Use the host's initial cgroup/mount namespaces with complete hierarchy visibility.
Docker's host PID must exist in this shell's /proc. A private cgroup namespace
often reports `0::/` inside the container, so that alone does not identify the
host hierarchy. Select the actual Python worker PID from docker top (PID 1 may
be docker-init) and set `worker_pid`. Verify the worker and init membership.
If the daemon is nested and a full host hierarchy cannot be inspected, record
the missing ancestors and leave effective enforcement unverified.

```bash
cat "/proc/$rootpid/cgroup" "/proc/$worker_pid/cgroup"
findmnt -rn -t cgroup,cgroup2 -o TARGET,FSROOT,FSTYPE,FS-OPTIONS

# Requires a full controller mount. Treat a subtree-only mount as incomplete.
read_chain() {
    local mount=$1 member=$2 dir file
    shift 2
    [[ "$mount" == /* && "$mount" != / && "$member" == /* ]] || return 1
    dir="${mount%/}${member}"
    dir="${dir%/}"
    if [ -z "$dir" ] || [ ! -d "$dir" ]; then
        printf 'Unresolved membership %s %s\n' "$mount" "$member"
        return 1
    fi
    while :; do
        printf '\n%s\n' "$dir"
        for file in "$@"; do
            printf '%s ' "$file"
            if [ -r "$dir/$file" ]; then cat "$dir/$file"; else echo unavailable; fi
        done
        [ "$dir" = "$mount" ] && break
        dir=${dir%/*}
    done
}
```

For cgroup v2, choose the cgroup2 mount whose FSROOT is `/`. If multiple
mounts exist, use the actual host controller mount with readable ancestors.
Run this for the worker and repeat in a subshell with `worker_pid` set to
the observed decoder PID. Missing limit files at the true hierarchy root can be normal.

```bash
member=$(awk -F: '$1=="0" && $2=="" {print $3}' "/proc/$worker_pid/cgroup")
mount=$(findmnt -rn -t cgroup2 -o TARGET,FSROOT | awk '$2=="/" {print $1; exit}')
[ -n "$mount" ] && [ -n "$member" ] &&
    read_chain "$mount" "$member" cgroup.controllers cgroup.subtree_control \
        cpu.max cpu.stat memory.max memory.current memory.events pids.max pids.current
```

On cgroup v1 use the actual membership and mount for each controller. This
also handles combined CPU/CPU-accounting mounts. On a hybrid host, use this
for controllers attached to v1 and the v2 procedure for those attached to
v2. The local test environment exposed v2 only.

```bash
for ctrl in cpu memory pids; do
    member=$(awk -F: -v c="$ctrl" 'index("," $2 ",", "," c ",") {print $3}' "/proc/$worker_pid/cgroup")
    mount=$(findmnt -rn -t cgroup -o TARGET,FSROOT,FS-OPTIONS |
        awk -v c="$ctrl" '$2=="/" && index("," $3 ",", "," c ",") {print $1; exit}')
    if [ -z "$mount" ] || [ -z "$member" ]; then
        printf '%s controller unresolved\n' "$ctrl"
        continue
    fi
    case "$ctrl" in
        cpu) read_chain "$mount" "$member" cpu.cfs_quota_us cpu.cfs_period_us cpu.stat ;;
        memory) read_chain "$mount" "$member" memory.limit_in_bytes memory.usage_in_bytes memory.failcnt memory.use_hierarchy memory.stat ;;
        pids) read_chain "$mount" "$member" pids.max pids.current ;;
    esac
done
```

For CPU compare finite quota/period ratios at every level. For memory and
pids use the smallest finite applicable limits. Ancestors may share budget
among siblings. For v1 memory check hierarchical accounting and
`hierarchical_memory_limit` where present. Treat `max`, v1 negative CPU
quota and v1 kernel unlimited-memory sentinel values as unlimited at that
level. Usage and counters are observations. A finite ancestor limit on a
shared group does not establish the intended per-worker controller settings.
For a pass establish an attributable worker limit and report any stricter
effective ancestor. Investigate overly restrictive limits as release drift.

## Observe a naturally running decoder

Use docker top again and identify a live ffprobe or ffmpeg descendant of the
actual audio worker, with Bubblewrap supervisor/namespace processes where
visible. Record the PID and parent chain while the process exists. Short probe
or transcode phases may exit before inspection. Never reuse a vanished PID as
evidence. Avoid recording argv, which may expose private identifiers or paths.

```bash
docker top "$worker" -eo pid,ppid,comm
# Set decoder_pid to the confirmed live decoder host PID.
ps -o pid,ppid,lstart,comm -p "$worker_pid,$decoder_pid"
readlink "/proc/$decoder_pid/exe"
for p in "$worker_pid" "$decoder_pid"; do
    for ns in user mnt pid net cgroup; do
        printf '%s %s ' "$p" "$ns"
        readlink "/proc/$p/ns/$ns"
    done
    cat "/proc/$p/cgroup"
    awk '/^(Name|PPid|Uid|Gid|NSpid|NoNewPrivs|Seccomp|Cap(Eff|Bnd)):/ ' "/proc/$p/status"
    cat "/proc/$p/attr/current"
done
awk '/^Max (cpu time|file size|open files|address space|stack size)/' "/proc/$decoder_pid/limits"
```

Resolve decoder membership and ancestors using the previous section. Check the
different user, mount, PID and network namespace identities and the restricted
command contract in the approved source. Compare worker and decoder effective
cgroup limits. Verify process caps with the user namespace in mind. Namespace
capabilities are not host capabilities. Recheck the process start time after
collecting evidence to catch PID reuse. A permission denial or absent active
decoder leaves direct subprocess enforcement unverified. Timeout termination is
tested locally with a delayed-child marker and is not exercised in production.

`apps/audio/decoder.py` invokes Bubblewrap with a fixed argument list,
`--unshare-all`, `--die-with-parent`, a new session and a cleared environment.
It mounts a read-only source and libraries and one writable output workspace.
`prlimit` executes the child with 512 MiB address space, 600 CPU seconds,
256 MiB per file, 64 descriptors and 8 MiB stack by default. FFmpeg/FFprobe
use restricted protocols and explicit thread budgets. The launcher times out
probe, transcode and PCM phases at 20, 480 and 120 seconds respectively.
Failure has no unsandboxed fallback. Per-process CPU time is distinct from
the cgroup CPU quota. Per-file output rlimits are distinct from the
application upload limit of 100 MiB and Nginx's 101 MiB request-body limit.
Confirm only the relevant non-secret approved settings when overrides apply.
Read the running web/worker values from the approved configuration and image
provenance. Do not send an upload to test the boundary during this procedure.

## Media capacity and mounts

Use the source from the worker's exact bind mount inspection, assigned to
`media_source`, and compare it with the in-container mount. Capture total,
available blocks and inodes. These commands do not scan directory contents.

```bash
findmnt --target "$media_source" -o TARGET,SOURCE,FSTYPE,OPTIONS
df -kP "$media_source"
df -iP "$media_source"
docker exec "$worker" sh -c 'df -kP /app/var/media /tmp; df -iP /app/var/media /tmp;
    awk '"'"'$5=="/app/var/media" || $5=="/tmp" {print}'"'"' /proc/self/mountinfo'
```

Staging, originals, playback, `work/decode-*` and anonymous decoder spools
share the media filesystem unless the operator arranged different nested
mounts. Inspect mountinfo for those paths if they have dedicated mounts.
The 64 MiB `/tmp` tmpfs is separate. Django's account ledger, post-processing
scratch check and per-file OS cap do not impose a media-volume quota.
Verify any operator-configured project, user, dataset or storage-service quota
from its read-only reporting tool and record the applicable project/user and
hard limit. A mount option alone does not establish a quota assignment.
For XFS with project quotas, the operator can use
`xfs_quota -x -c 'report -p -h' "$filesystem_mount"` and record only the
confirmed assigned media project. If none is configured, record no dedicated
quota and treat free space as an observation. Existing attempt cleanup runs on
normal exit. Abandoned files use the existing retention and reference-aware
cleanup. Do not run cleanup, a recursive scan or filesystem modifications.

## Evidence record

Enter live values from the approved production host. This milestone had no
authorized production observation, so each production row starts UNVERIFIED.

| Control | Expected value | Observed value | Evidence source | Result |
|---|---|---|---|---|
| CPU quota | 1 CPU and report stricter ancestors | — | Docker fields, worker/decoder controller paths | UNVERIFIED |
| Memory | 805306368 bytes and report stricter ancestors | — | Docker fields, memory controller | UNVERIFIED |
| PID/task limit | 64 by default or approved finite override | — | Docker fields, pids controller | UNVERIFIED |
| Bubblewrap | Observed descendant runs in separate user/mount/PID/network namespaces | — | Process tree and namespace inodes | UNVERIFIED |
| Address space | 536870912 bytes by default | — | Decoder proc limits, approved runtime setting | UNVERIFIED |
| CPU time | 600 seconds | — | Decoder proc limits | UNVERIFIED |
| Open file descriptors | 64 | — | Decoder proc limits | UNVERIFIED |
| Decoder file size | 268435456 bytes by default | — | Decoder proc limits and configured scratch setting | UNVERIFIED |
| Input size | 104857600 application bytes by default | — | Running release provenance and approved web limit, plus source tests | UNVERIFIED |
| Worker identity | UID/GID 1000 in container | — | Docker user, proc identity and mapping | UNVERIFIED |
| Root and sandbox policy | Read-only, NNP, cap-drop ALL, scoped seccomp, approved LSM profile where applicable | — | Docker options, proc status and LSM label | UNVERIFIED |
| Network isolation | Internal backend only and no published ports | — | Docker inspect, network inspect and existing activity | UNVERIFIED |
| Mount boundaries | Writable media bind and bounded tmpfs, no additional application write mounts | — | Docker inspect and mountinfo | UNVERIFIED |
| Media-volume capacity | Sustained free blocks/inodes per operator policy, quota separately documented | — | df, mount and actual quota assignment | UNVERIFIED |
| Temporary storage | 64 MiB /tmp tmpfs, job work on media mount | — | Docker fields, mountinfo, df and release paths | UNVERIFIED |

Use PASS when applicable live evidence establishes the expected setting.
Use FAIL for a confirmed divergent configuration, an unlimited or overly high
worker limit, missing required isolation, or inadequate capacity against the
operator's threshold. Use UNVERIFIED for unavailable evidence. Use NOT
APPLICABLE with a reason for deliberately unused controls, such as AppArmor
on a host using a different approved LSM. For a discovered stricter shared
ancestor, report the worker setting and effective lower bound separately.
A successful render is evidence of configuration only.

## Follow-up for discrepancies

| Symptom | Review | Evidence after separately authorized correction |
|---|---|---|
| Render mismatch | Release checkout, overlay order and interpolation environment | Filtered render for the exact project |
| Docker metadata differs from render | Deployed project, stale container or unsupported translation | Running image/container identity and selected HostConfig fields |
| Docker metadata matches but limit is missing | Daemon cgroup driver, rootless controller delegation, nesting and ancestor visibility | Worker and decoder host memberships and writable/delegated controller setup as appropriate, plus live effective limits |
| Decoder rlimits or namespaces differ | Running image, actual launcher, mapped UID, seccomp and host LSM | A naturally occurring decoder's process tree, labels, namespaces and limits |
| Unexpected mounts, low space or missing storage quota | Active mounts, reserved capacity and filesystem-specific quota configuration | Mount, available blocks/inodes and assigned hard quota |
| Unexpected privileges or exposure | Actual cgroup/network modes, capabilities, port bindings and approved overlays | Live container settings, process restrictions and internal backend network |

Any change to host settings, limits, profiles, image or container lifecycle
requires a separately approved operational task. This runbook only gathers
evidence.

## Local reconciliation and verification

The default Docker context pointed to the local Unix socket. Docker client and
server were 29.9.2, Compose v2.40.3 and cgroup v2. The daemon reported rootless
mode, cgroup driver `none`, and the warning “Running in rootless-mode without
cgroups. Systemd is required to enable cgroups in rootless-mode.” No local audio
worker was running. An isolated cached-image probe briefly ran sleep, with no
persistent mounts and no network. The daemon recorded the flags. Its init and
exec process both reported `0::/` inside, and the visible host PID also
reported `0::/` from this workspace. The same bounds were visible in the
workspace's cgroup mount. Its controller list included cpu, memory, and pids,
with blank subtree control. The matching limits alone cannot identify the
outer host path, but the daemon explicitly confirms it does not manage
rootless cgroups. The surrounding limits therefore do not demonstrate the
requested per-container restrictions. Private cgroup namespace display is
not evidence of controller delegation.

| Control | Definition | Compose result | Local container configuration | Local runtime |
|---|---|---|---|---|
| CPU | `deploy/compose.production.yaml` service cpus | 1.0 | NanoCPUs 1000000000, quota/period stored as 0/0 | cpu.max 400000/100000, four CPUs at the visible level |
| Memory | Worker mem_limit | 768 MiB | 805306368 bytes | memory.max 34359738368, 32 GiB |
| Tasks | Worker pids_limit with `NOCTA_WORKER_PIDS_LIMIT` | 64 default, 80 override tested | 64 | pids.max max |
| Decoder address space | `nocta/settings/base.py` and decoder prlimit | Default from Django | Not a Docker field | 512 MiB, M19 namespace test |
| Decoder CPU time | Decoder prlimit | Not a Compose field | Not a Docker field | 600 seconds, M19 namespace test |
| Descriptors | Decoder prlimit | Not a Compose field | Not a Docker field | 64, M19 namespace test |
| Decoder per-file size | Django scratch setting and decoder prlimit | Default from Django | Not a Docker field | 256 MiB, M19 namespace test |
| Upload input size | Django upload setting and `apps/audio/uploads.py` | Default from Django | Not a Docker field | 100 MiB default, M19 bounded upload tests |
| Scratch | Media bind, decoder work directory and /tmp | Media bind and 64 MiB tmpfs | Probe had tmpfs only | Probe /tmp 65536 KiB; deployed media capacity unverified |

The local probe independently showed UID/GID 1000, zero effective
capabilities, NoNewPrivs 1 and Seccomp 2. The probe's network was intentionally
none. Production rendering showed an internal backend network and a writable
media bind. Neither the running production image nor its actual host have
been inspected.

Compose v2.40.3 rejected the original AppArmor overlay because the merge
duplicated security options. The overlay now adds only the AppArmor option.
The base file provides seccomp and no-new-privileges in both modes. The existing
configuration validator asserts the base resource defaults and that merging
the overlay with a synthetic PID override preserves every other audio-worker
field. The correction is local and does not address the local daemon's
controller delegation. No production application or configured limit changed.

### Local commands

Run from the repository root. The validator renders base and merged
configurations with synthetic inputs and checks the filtered structure.

```bash
docker context show
docker context inspect default --format '{{.Endpoints.docker.Host}}'
docker version --format '{{.Client.Version}} {{.Server.Version}}'
docker compose version
docker info --format '{{.CgroupVersion}} {{.CgroupDriver}} {{json .SecurityOptions}} {{json .Warnings}}'
docker ps -a --format '{{.Names}} {{.Image}} {{.Status}}'
docker image ls --format '{{.Repository}}:{{.Tag}}'
cat /proc/self/cgroup
findmnt -n -t cgroup2 -o TARGET,FSROOT,OPTIONS
for f in cpu.max memory.max pids.max cgroup.controllers cgroup.subtree_control; do cat "/sys/fs/cgroup/$f"; done
.venv/bin/python scripts/validate_deployment_files.py
.venv/bin/ruff check scripts/validate_deployment_files.py
.venv/bin/ruff format --check scripts/validate_deployment_files.py
git diff --check
```

The disposable local container command uses an existing image and exits after
20 seconds. The host PID was read while the container was running. The earlier
container inspection selected HostConfig fields only, as in the runbook.

```bash
probe=$(docker run --pull never --detach --rm --network none --user 1000:1000 --init --read-only --tmpfs /tmp:mode=1777,size=64m --cap-drop ALL --security-opt no-new-privileges:true --security-opt seccomp=deploy/media-worker-seccomp.json --cpus 1 --memory 768m --pids-limit 64 nocta-creator-test:ci sleep 20)
docker inspect --format '{{.HostConfig.NanoCpus}} {{.HostConfig.CpuQuota}} {{.HostConfig.CpuPeriod}} {{.HostConfig.Memory}} {{.HostConfig.PidsLimit}}' "$probe"
docker exec "$probe" sh -ec 'id; cat /proc/1/cgroup /proc/self/cgroup; for f in cpu.max cpu.stat memory.max memory.current memory.events pids.max pids.current; do echo "$f"; cat "/sys/fs/cgroup/$f"; done; awk "/^(NoNewPrivs|Seccomp|CapEff):/" /proc/1/status; readlink /proc/1/ns/cgroup; df -k /tmp'
pid=$(docker inspect -f '{{.State.Pid}}' "$probe")
cat "/proc/$pid/cgroup"
readlink "/proc/$pid/ns/cgroup"
```

Base render and the final AppArmor merge both passed. The initial merge failed
validation as described above. The validator, Ruff lint and formatting, and
Git whitespace checks passed. No application tests were rerun for the overlay
and documentation change. M19's 50 focused tests are prior evidence for the
unchanged application. The v1 branch could be checked for shell syntax only
because the local daemon exposes v2. No production preflight, image rebuild,
load test or hosted CI ran.

All nine Bash blocks passed `bash -n`. Two shell checks against a temporary
controller tree verified leaf-to-root traversal and membership already at the
mount root. These are procedure checks, separate from live cgroup v1 evidence.
The local probe exited and Docker removed that exact container automatically.
