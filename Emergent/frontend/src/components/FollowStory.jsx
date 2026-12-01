import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bell, BellOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";

// Signed-in readers follow a live storybook; new-chapter emails go to their account address.
export const FollowStory = ({ shareId }) => {
  const { user } = useAuth();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const key = ["story-follow", shareId];
  const { data, isLoading } = useQuery({ queryKey: key, enabled: !!user, retry: false,
    queryFn: () => api.get(`/ww/stories/${shareId}/follow`).then((r) => r.data) });
  if (user && (isLoading || !data?.can_follow)) return null;
  const toggle = async () => {
    if (!user) { navigate("/login", { state: { from: `/story/${shareId}` } }); return; }
    try {
      const { data: d } = data?.following ? await api.delete(`/ww/stories/${shareId}/follow`) : await api.post(`/ww/stories/${shareId}/follow`);
      qc.setQueryData(key, d);
      toast.success(d.following ? "You'll get an email when a new chapter is added" : "You no longer follow this storybook");
    } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Button variant="outline" onClick={toggle} className="border-gold/40 bg-void/60 backdrop-blur" data-testid="story-follow-button">
      {data?.following ? <BellOff size={14} className="mr-2" /> : <Bell size={14} className="mr-2" />}
      {!user ? "Sign in to follow new chapters" : data?.following ? "Following · unfollow" : "Follow new chapters"}
    </Button>
  );
};
