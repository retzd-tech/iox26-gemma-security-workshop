import hashlib
import json
import argparse
import sys
import os

def main():
    parser = argparse.ArgumentParser(description="AI Compliance Auditor: Verify Audit Log Integrity and Report Security Incidents.")
    parser.add_argument("--log-file", default="../orchestrator/compliance_audit.log", help="Path to the compliance_audit.log file")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.log_file):
        print(f"❌ ERROR: Audit log not found at {args.log_file}")
        sys.exit(1)

    salt = "Gemma-Enterprise"
    
    print("🔍 Scanning Audit Log for Tampering & Security Incidents...\n")
    
    valid_count = 0
    tampered_count = 0
    legacy_count = 0
    
    security_incidents = {
        "ingress_blocked": 0,
        "egress_blocked": 0
    }
    threat_models_seen = {}

    with open(args.log_file, "r") as f:
        for line_num, line in enumerate(f, 1):
            if not line.strip():
                continue
                
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            
            event_type = entry.get("event_type")
            status = entry.get("status")
            
            # 1. Security Incident Tracking
            if status == "blocked":
                if event_type == "ingress_scan":
                    security_incidents["ingress_blocked"] += 1
                elif event_type == "egress_scan":
                    security_incidents["egress_blocked"] += 1
                
                details = entry.get("details", {})
                threat_model = details.get("owasp_threat_model", "Unknown")
                threat_models_seen[threat_model] = threat_models_seen.get(threat_model, 0) + 1
                
            # 2. Cryptographic Verification
            elif event_type == "pipeline_success":
                details = entry.get("details", {})
                metadata = details.get("metadata", {})
                
                log_timestamp = metadata.get("timestamp")
                log_signature = metadata.get("synthetic_signature")
                generated_text = details.get("generated_text")
                
                if not log_timestamp or not log_signature:
                    continue
                
                # If text wasn't logged (legacy entries), we can't cryptographically verify it
                if generated_text is None:
                    legacy_count += 1
                    continue
                
                # Reconstruct the hash exactly as the core inference API did
                verification_string = f"{generated_text}{log_timestamp}{salt}"
                recreated_hash = hashlib.sha256(verification_string.encode()).hexdigest()
                
                if recreated_hash == log_signature:
                    valid_count += 1
                else:
                    print(f"❌ TAMPERING DETECTED at line {line_num} (Timestamp: {entry.get('timestamp')})")
                    print(f"   The logged text does not match the cryptographic signature!")
                    print(f"   Expected Signature: {log_signature}")
                    print(f"   Actual Hash:        {recreated_hash}\n")
                    tampered_count += 1

    # --- Print Reports ---
    print(f"🛡️  Security Incident Report:")
    print(f"   🛑 Ingress Threats Blocked (e.g. Prompt Injection): {security_incidents['ingress_blocked']}")
    print(f"   🛑 Egress Leaks Prevented (e.g. Sensitive Data):    {security_incidents['egress_blocked']}")
    
    if threat_models_seen:
        print("   🔍 OWASP Threat Models Detected:")
        for model, count in sorted(threat_models_seen.items()):
            print(f"      - {model}: {count}")
    else:
        print("   ✅ No security threats detected in this log.")
        
    print(f"\n📊 Cryptographic Audit Summary:")
    print(f"   ✅ Verified Entries: {valid_count}")
    print(f"   ❌ Tampered Entries: {tampered_count}")
    
    if legacy_count > 0:
        print(f"   ⚠️  Unverifiable Legacy Entries (Missing Text): {legacy_count}")

    if tampered_count > 0:
        print("\n🚨 WARNING: The audit log has been altered. Chain of custody is broken.")
        sys.exit(1)
    else:
        print("\n✅ Audit Log Integrity Verified. All logged texts cryptographically match their AI signatures.")
        sys.exit(0)

if __name__ == "__main__":
    main()