"""Issue one private LAN certificate. Never save the signing key or change system trust."""
import argparse
from datetime import datetime, timedelta, timezone
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path


def issue(address, folder):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    ip = IPv4Address(address)
    if not any(ip in IPv4Network(net) for net in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')):
        raise ValueError('Use a private home network IPv4 address.')
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=365)
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f'OpenStoryReader Home {ip}')])
    signing = ec.generate_private_key(ec.SECP256R1())
    key = ec.generate_private_key(ec.SECP256R1())

    def certificate(name, public_key, ca):
        return (x509.CertificateBuilder().subject_name(name).issuer_name(issuer)
                .public_key(public_key).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=5)).not_valid_after(expires)
                .add_extension(x509.BasicConstraints(ca, 0 if ca else None), critical=True)
                .add_extension(x509.KeyUsage(not ca, False, False, False, False, ca, ca, False, False), critical=True)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(public_key), critical=False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(signing.public_key()), critical=False))

    root = certificate(issuer, signing.public_key(), True).sign(signing, hashes.SHA256())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, str(ip))])
    server = (certificate(name, key.public_key(), False)
              .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]), critical=False)
              .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
              .sign(signing, hashes.SHA256()))

    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    pem = serialization.Encoding.PEM
    with (folder/'reader.key').open('xb') as stream:
        (folder/'reader.key').chmod(0o600)
        stream.write(key.private_bytes(pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    (folder/'reader.pem').write_bytes(server.public_bytes(pem))
    (folder/'home-ca.crt').write_bytes(root.public_bytes(pem))
    print(f'Host {ip} · expires {expires.date()} UTC')
    print('home-ca.crt SHA-256', root.fingerprint(hashes.SHA256()).hex(':').upper())
    print('Transfer only home-ca.crt. Keep reader.key private.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('address', help='Home server IPv4 address')
    parser.add_argument('folder', type=Path, help='New private output directory outside the library')
    args = parser.parse_args()
    try:
        issue(args.address, args.folder.expanduser())
    except ImportError:
        parser.error('Install the optional tls extra to create certificates.')
    except (OSError, ValueError) as error:
        parser.error(str(error))
