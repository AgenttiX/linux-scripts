"""A script for cleaning LibreNMS spam from Slack channel history."""

import os.path

from slack_cleaner2 import SlackCleaner
from slack_cleaner2.model import SlackChannel, SlackUser


class Slack(SlackCleaner):
    """Slack cleaner with helpers for finding channels and users."""

    def get_channel(self, name: str) -> SlackChannel:
        """Get a channel by its name.

        :param name: name of the channel
        :return: the channel
        :raises StopIteration: if the channel is not found
        """
        return next(ch for ch in self.conversations if ch.name == name)

    def get_user(self, key: str) -> SlackUser:
        """Get a user by its ID or name.

        :param key: ID or name of the user
        :return: the user
        :raises StopIteration: if the user is not found
        """
        return next(user for user in self.users if key in (user.id, user.name))


def main() -> None:
    """Delete LibreNMS alert messages from the it-alerts channel."""
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    with open(os.path.join(repo_root, "keys", "slack-cleaner.txt")) as file:
        key = file.readline()

    print("Connecting")
    slack = Slack(key)

    print("Users:")
    print(slack.users)
    print("Channels:")
    print(slack.conversations)

    # user = slack.get_user("librenms")
    channel = slack.get_channel("it-alerts")

    deletable = [
        "Device Down! Due to no ICMP response",
        "Ping Latency",
        "recovered from Service up/down",
        "Sensor over limit - Check Device",
        "Service up/down",
        "SNMP not responding on Device",
    ]

    for msg in channel.msgs():
        if msg.bot and not msg.user and "attachments" in msg.json:
            for attachment in msg.json["attachments"]:
                if "fallback" in attachment:
                    fallback = attachment["fallback"]
                    if any(text in fallback for text in deletable):
                        print(fallback)
                        msg.delete()
                        # Delete each message only once
                        break


if __name__ == "__main__":
    main()
