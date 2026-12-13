"""Report the reviewed candidate digest. No writes, staging or publishing."""
import argparse
from build_november_release import checked_candidate


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    files, checksum = checked_candidate()
    print(f'Preview only ({len(files)} files). Compare the reviewed changes before pinning.')
    print(f'Candidate SHA256: {checksum}')


if __name__ == '__main__':
    main()
