#!/bin/bash
# IST cross-JDK mutation stability driver. Runs INSIDE sqj-job isolation on ASUS.
# Working dir: /home/instinct/sqj-work/handoff/ist
set -uo pipefail
SQJ=/home/instinct/sqj-work
IST=$SQJ/handoff/ist
DATA=$IST/data
MVN=$SQJ/tools/apache-maven-3.9.9/bin/mvn
M2=$SQJ/.m2
LOCK=$SQJ/handoff/HEAVY_LOCK
mkdir -p "$DATA"
export MAVEN_OPTS=-Xmx1536m

log() { echo "[$(date -Is)] $*"; }

# --- HEAVY_LOCK acquire (retry 60s, log waits) ---
while ! mkdir "$LOCK" 2>/dev/null; do
  log "HEAVY_LOCK held by another job; waiting 60s"
  sleep 60
done
log "HEAVY_LOCK acquired"
trap 'rmdir "$LOCK" 2>/dev/null; log "HEAVY_LOCK released"' EXIT

# --- env record ---
{
  echo "recorded_at=$(date -Is)"
  echo "host=$(hostname)"
  for v in 21 25; do
    echo "--- jdk$v ---"
    "$SQJ/tools/jdk$v/bin/java" -version 2>&1
  done
  echo "--- maven ---"
  "$MVN" -version 2>&1 | head -n 3
  echo "--- pitest artifacts ---"
  ls "$M2/org/pitest/pitest-maven/" "$M2/org/pitest/pitest-junit5-plugin/" 2>&1
} > "$DATA/env_record.txt" 2>&1
cat "$DATA/env_record.txt"

# class list: project|targetClass|targetTest|short
CLASSES=(
"commons-lang|org.apache.commons.lang3.math.NumberUtils|org.apache.commons.lang3.math.NumberUtilsTest|NumberUtils"
"commons-lang|org.apache.commons.lang3.math.Fraction|org.apache.commons.lang3.math.FractionTest|Fraction"
"commons-lang|org.apache.commons.lang3.BooleanUtils|org.apache.commons.lang3.BooleanUtilsTest|BooleanUtils"
"commons-lang|org.apache.commons.lang3.Validate|org.apache.commons.lang3.ValidateTest|Validate"
"commons-collections|org.apache.commons.collections4.map.LRUMap|org.apache.commons.collections4.map.LRUMapTest|LRUMap"
"commons-collections|org.apache.commons.collections4.map.LinkedMap|org.apache.commons.collections4.map.LinkedMapTest|LinkedMap"
"commons-collections|org.apache.commons.collections4.map.MultiKeyMap|org.apache.commons.collections4.map.MultiKeyMapTest|MultiKeyMap"
"commons-collections|org.apache.commons.collections4.list.TreeList|org.apache.commons.collections4.list.TreeListTest|TreeList"
"commons-collections|org.apache.commons.collections4.ListUtils|org.apache.commons.collections4.ListUtilsTest|ListUtils"
"commons-collections|org.apache.commons.collections4.SetUtils|org.apache.commons.collections4.SetUtilsTest|SetUtils"
"commons-collections|org.apache.commons.collections4.MapUtils|org.apache.commons.collections4.MapUtilsTest|MapUtils"
"commons-collections|org.apache.commons.collections4.queue.CircularFifoQueue|org.apache.commons.collections4.queue.CircularFifoQueueTest|CircularFifoQueue"
)

run_one() {
  local proj="$1" tclass="$2" ttest="$3" short="$4" jdk="$5" rerun="${6:-}"
  local tag="${proj}__${short}__jdk${jdk}${rerun}"
  local out="$DATA/$tag"
  mkdir -p "$out"
  if [ -f "$out/JOB_DONE" ] && [ -s "$out/mutations.xml" ]; then
    log "SKIP $tag (already done)"
    return 0
  fi
  log "START $tag"
  local start_s end_s
  start_s=$(date +%s)
  cd "$SQJ/work/$proj" || { echo "CD_FAIL" > "$out/JOB_DONE"; return 1; }
  export JAVA_HOME="$SQJ/tools/jdk$jdk"
  export PATH="$JAVA_HOME/bin:$PATH"

  # baseline gate: target test class must pass unmutated
  timeout 1200 "$MVN" -o -B -Dmaven.repo.local="$M2" -Dcommons.jacoco.version=0.8.16 test \
    -Dtest="$ttest" -DfailIfNoTests=false -Dsurefire.failIfNoSpecifiedTests=false \
    > "$out/baseline.log" 2>&1
  local brc=$?
  echo "baseline_rc=$brc" > "$out/baseline.rc"
  if [ $brc -ne 0 ]; then
    log "BASELINE_FAIL $tag rc=$brc (PIT skipped)"
    echo "BASELINE_FAIL" > "$out/JOB_DONE"
    return 0
  fi
  log "BASELINE_OK $tag"

  # PIT
  timeout 1800 "$MVN" -o -B -Dmaven.repo.local="$M2" -Dcommons.jacoco.version=0.8.16 org.pitest:pitest-maven:1.31.0:mutationCoverage \
    -DtargetClasses="$tclass" \
    -DtargetTests="$ttest" \
    -DoutputFormats=XML,HTML \
    -DtimestampedReports=false \
    -DreportsDirectory="$out" \
    -Dthreads=2 \
    -DtimeoutFactor=1.25 \
    -DtimeoutConstant=4000 \
    -Dmutators=DEFAULTS \
    -DadditionalClasspathElements="$M2/org/pitest/pitest-junit5-plugin/1.2.3/pitest-junit5-plugin-1.2.3.jar" \
    -DjvmArgs=-Xmx768m \
    > "$out/pit.log" 2>&1
  local prc=$?
  end_s=$(date +%s)
  echo "pit_rc=$prc wall_s=$((end_s-start_s))" > "$out/pit.rc"
  if [ -s "$out/mutations.xml" ]; then
    log "PIT_OK $tag rc=$prc wall_s=$((end_s-start_s))"
    echo "OK" > "$out/JOB_DONE"
  else
    log "PIT_FAIL $tag rc=$prc wall_s=$((end_s-start_s))"
    echo "PIT_FAIL" > "$out/JOB_DONE"
  fi
}

# per (project, jdk): clean test-compile once
for jdk in 21 25; do
  for proj in commons-lang commons-collections; do
    log "COMPILE $proj jdk$jdk"
    cd "$SQJ/work/$proj" || exit 1
    export JAVA_HOME="$SQJ/tools/jdk$jdk"
    export PATH="$JAVA_HOME/bin:$PATH"
    timeout 1800 "$MVN" -o -B -Dmaven.repo.local="$M2" -Dcommons.jacoco.version=0.8.16 clean test-compile \
      > "$DATA/compile__${proj}__jdk${jdk}.log" 2>&1
    crc=$?
    echo "compile_rc=$crc" > "$DATA/compile__${proj}__jdk${jdk}.rc"
    log "COMPILE_DONE $proj jdk$jdk rc=$crc"
    if [ $crc -ne 0 ]; then
      log "COMPILE_FAIL $proj jdk$jdk; its classes will baseline-fail individually"
    fi
    for entry in "${CLASSES[@]}"; do
      IFS='|' read -r p tc tt sh <<< "$entry"
      [ "$p" = "$proj" ] || continue
      run_one "$p" "$tc" "$tt" "$sh" "$jdk"
    done
  done
done

log "ALL_MAIN_DONE"
echo "DONE" > "$IST/MAIN_DONE.marker"
