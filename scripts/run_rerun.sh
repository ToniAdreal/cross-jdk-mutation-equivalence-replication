#!/bin/bash
# IST rerun driver: re-runs PIT for classes with flips (contract section 3).
# Reads rerun_list.txt (one line per class: project|targetClass|targetTest|short)
# in the ist handoff dir. Runs inside sqj-job isolation.
set -uo pipefail
SQJ=/home/instinct/sqj-work
IST=$SQJ/handoff/ist
DATA=$IST/data
MVN=$SQJ/tools/apache-maven-3.9.9/bin/mvn
M2=$SQJ/.m2
LOCK=$SQJ/handoff/HEAVY_LOCK
export MAVEN_OPTS=-Xmx1536m
log() { echo "[$(date -Is)] $*"; }
while ! mkdir "$LOCK" 2>/dev/null; do log "HEAVY_LOCK held; waiting 60s"; sleep 60; done
log "HEAVY_LOCK acquired (rerun)"
trap 'rmdir "$LOCK" 2>/dev/null; log "HEAVY_LOCK released (rerun)"' EXIT

while IFS='|' read -r proj tclass ttest short; do
  [ -n "$proj" ] || continue
  for jdk in 21 25; do
    tag="${proj}__${short}__jdk${jdk}_rerun"
    out="$DATA/$tag"
    mkdir -p "$out"
    if [ -f "$out/JOB_DONE" ] && [ -s "$out/mutations.xml" ]; then
      log "SKIP $tag"; continue
    fi
    log "START $tag"
    cd "$SQJ/work/$proj" || { echo CD_FAIL > "$out/JOB_DONE"; continue; }
    export JAVA_HOME="$SQJ/tools/jdk$jdk"
    export PATH="$JAVA_HOME/bin:$PATH"
    # Recompile under this JDK first: target/ may hold the other JDK's bytecode.
    timeout 1800 "$MVN" -o -B -Dmaven.repo.local="$M2" -Dcommons.jacoco.version=0.8.16 clean test-compile \
      > "$out/compile.log" 2>&1
    crc=$?
    echo "compile_rc=$crc" > "$out/compile.rc"
    if [ $crc -ne 0 ]; then echo COMPILE_FAIL > "$out/JOB_DONE"; log "COMPILE_FAIL $tag"; continue; fi
    start_s=$(date +%s)
    timeout 1800 "$MVN" -o -B -Dmaven.repo.local="$M2" -Dcommons.jacoco.version=0.8.16 org.pitest:pitest-maven:1.31.0:mutationCoverage \
      -DtargetClasses="$tclass" -DtargetTests="$ttest" \
      -DoutputFormats=XML,HTML -DtimestampedReports=false \
      -DreportsDirectory="$out" -Dthreads=2 -DtimeoutFactor=1.25 -DtimeoutConstant=4000 \
      -Dmutators=DEFAULTS \
      -DadditionalClasspathElements="$M2/org/pitest/pitest-junit5-plugin/1.2.3/pitest-junit5-plugin-1.2.3.jar" \
      -DjvmArgs=-Xmx768m > "$out/pit.log" 2>&1
    prc=$?
    end_s=$(date +%s)
    echo "pit_rc=$prc wall_s=$((end_s-start_s))" > "$out/pit.rc"
    if [ -s "$out/mutations.xml" ]; then echo OK > "$out/JOB_DONE"; log "PIT_OK $tag"; else echo PIT_FAIL > "$out/JOB_DONE"; log "PIT_FAIL $tag rc=$prc"; fi
  done
done < "$IST/rerun_list.txt"
echo DONE > "$IST/RERUN_DONE.marker"
log "RERUN_ALL_DONE"
